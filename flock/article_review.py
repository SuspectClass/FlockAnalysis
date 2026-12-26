"""Durable import and application of standalone article-review exports."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import os
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from .agency_sources import load_agency_names
from .agency_names import identity
from .config import BASE_DIR
from .ij_data import IjPaths

CODE_DIR = Path(__file__).resolve().parents[1]
# Defaults for the Novi report; other projects pass their own data directory's files.
ARTICLE_REVIEW_STORE = IjPaths(BASE_DIR / "data" / "novi").review_file
MISUSE_SOURCE_FILE = BASE_DIR / "data" / "novi" / "ij" / "ij_alpr_abuse.csv"
FIELDS = [
    "record_type", "original_source_url", "incident_id", "association_id",
    "agency_key", "agency_label", "human_decision", "human_confidence",
    "human_evidence", "human_notes", "human_reviewer", "reviewed_at",
    "base_revision", "correction_source_title", "correction_source_url",
    "correction_notes", "corrected_incident_type", "corrected_date_display",
    "corrected_summary", "supplementary_url", "supplementary_text",
    "supplementary_source_count", "applies_to_incidents", "notebooks",
]
DECISION_ALIASES = {
    "proposed": "pending", "unreviewed": "pending", "uncertain": "pending",
    "unavailable": "pending", "accept": "accepted", "reject": "rejected",
}
DECISIONS = {"pending", "accepted", "rejected", "unmatched"}


def normalize_decision(value, notes=""):
    """Convert prior UI decision codes to the current stored values."""
    original = str(value or "").strip()
    normalized = DECISION_ALIASES.get(original, original)
    notes = str(notes or "").strip()
    if original in {"uncertain", "unavailable"}:
        marker = f"Prior decision: {original}."
        if marker not in notes:
            notes = " ".join(part for part in (notes, marker) if part)
    return normalized, notes


def _record_key(row):
    kind, url = row.get("record_type", ""), row.get("original_source_url", "")
    if kind == "association":
        return kind, url, row.get("association_id", ""), row.get("notebooks", "")
    if kind == "incident_correction":
        return kind, url, row.get("incident_id", "")
    if kind == "supplementary_source":
        return kind, url, row.get("supplementary_url", "")
    return kind, url


def _read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _known_articles(source_file=MISUSE_SOURCE_FILE):
    frame = pd.read_csv(source_file, sep="\t" if str(source_file).lower().endswith((".tsv", ".tab")) else ",",
                        encoding="utf-8-sig", dtype=str).fillna("")
    if "original_source_url" not in frame:
        raise ValueError(f"Review input must contain original_source_url: {source_file}")
    urls = set(frame.original_source_url.str.strip())
    incidents: dict[str, set[str]] = {}
    if "incident_id" in frame:
        for row in frame[["original_source_url", "incident_id"]].to_dict("records"):
            incidents.setdefault(row["original_source_url"].strip(), set()).add(row["incident_id"].strip())
    if "incident_ids" in frame:
        for row in frame[["original_source_url", "incident_ids"]].to_dict("records"):
            ids = {part.strip() for part in row["incident_ids"].split("|") if part.strip()}
            incidents.setdefault(row["original_source_url"].strip(), set()).update(ids)
    for url in urls:
        incidents.setdefault(url, set())
    return urls, incidents


def agency_names_by_key(agency_files):
    """Map each agency key ("STATE|normalized name") to its Flock organization name.

    The names come from the agency list files (see load_agency_names). A name
    whose state or normalized form cannot be determined is skipped.
    """
    names_by_key = {}
    for name in load_agency_names(agency_files):
        state, key = identity(name)
        if state and key:
            names_by_key[f"{state}|{key}"] = name
    return names_by_key


def _validate(rows, *, agency_files, source_file=MISUSE_SOURCE_FILE):
    if not rows:
        raise ValueError("Review CSV contains no rows.")
    known_urls, incidents = _known_articles(source_file)
    agency_names = agency_names_by_key(agency_files)
    seen = set()
    rows_by_url: dict[str, list[dict[str, str]]] = {}
    for line, source in enumerate(rows, start=2):
        if str(source.get("schema_version", "")).strip() != "1":
            raise ValueError(f"Row {line}: schema_version must be 1.")
        row = {field: str(source.get(field, "") or "") for field in FIELDS}
        kind, url = row["record_type"].strip(), row["original_source_url"].strip()
        if kind not in {"association", "article_correction", "incident_correction", "supplementary_source"}:
            raise ValueError(f"Row {line}: unsupported record_type {kind!r}.")
        if not url or url not in known_urls:
            raise ValueError(f"Row {line}: unknown or blank original_source_url: {url!r}.")
        row["record_type"], row["original_source_url"] = kind, url
        if (kind == "incident_correction" and not row["incident_id"].strip()
                and not any(row[field].strip() for field in (
                    "corrected_incident_type", "corrected_date_display", "corrected_summary"))):
            # Earlier page exports omitted incident_id; empty placeholder rows are no-ops.
            continue
        key = _record_key(row)
        if key in seen:
            raise ValueError(f"Row {line}: duplicate {kind} record for {url}.")
        seen.add(key)
        rows_by_url.setdefault(url, []).append(row)
        if kind == "association":
            decision, row["human_notes"] = normalize_decision(
                row["human_decision"], row["human_notes"])
            row["human_decision"] = decision
            agency_key = row["agency_key"].strip()
            if not row["association_id"].strip():
                raise ValueError(f"Row {line}: association_id is required.")
            if decision not in DECISIONS:
                raise ValueError(f"Row {line}: unsupported decision {decision!r}.")
            if agency_key and agency_key not in agency_names:
                raise ValueError(f"Row {line}: agency key is not in the agency list: {agency_key}.")
            if decision == "unmatched" and agency_key:
                raise ValueError(f"Row {line}: unmatched rows must not select an agency key.")
            if decision == "accepted":
                if not agency_key:
                    raise ValueError(f"Row {line}: accepted associations require an agency key from the agency list.")
                if not row["human_reviewer"].strip():
                    raise ValueError(f"Row {line}: accepted associations require a reviewer.")
            if agency_key:
                row["agency_label"] = agency_names[agency_key]
            scope = [part.strip() for part in row["applies_to_incidents"].split("|") if part.strip()]
            unknown = [part for part in scope if incidents[url] and part not in incidents[url]]
            if unknown:
                raise ValueError(f"Row {line}: applies_to_incidents lists incidents not under {url}: {', '.join(unknown)}.")
            row["applies_to_incidents"] = " | ".join(scope)
        elif kind == "article_correction":
            corrected_url = row["correction_source_url"].strip()
            if corrected_url and not corrected_url.startswith(("https://", "http://")):
                raise ValueError(f"Row {line}: correction_source_url must use HTTP or HTTPS.")
        elif kind == "incident_correction":
            incident_id = row["incident_id"].strip()
            if incident_id not in incidents[url]:
                raise ValueError(f"Row {line}: incident {row['incident_id']!r} is not associated with {url}.")
        elif kind == "supplementary_source":
            if not row["supplementary_url"].strip().startswith(("https://", "http://")):
                raise ValueError(f"Row {line}: supplementary_url must use HTTP or HTTPS.")
            if not row["supplementary_text"].strip():
                raise ValueError(f"Row {line}: supplementary_text is required.")
    for url, group in rows_by_url.items():
        article_rows = [r for r in group if r["record_type"] == "article_correction"]
        supplement_rows = [r for r in group if r["record_type"] == "supplementary_source"]
        if len(article_rows) > 1:
            raise ValueError(f"Duplicate article_correction rows for {url}.")
        if article_rows:
            expected = article_rows[0]["supplementary_source_count"].strip()
            if expected:
                try:
                    count = int(expected)
                except ValueError as exc:
                    raise ValueError(f"{url}: supplementary_source_count must be a whole number.") from exc
                if count < 0 or count != len(supplement_rows):
                    raise ValueError(f"{url}: CSV declares {expected} supplementary sources but contains {len(supplement_rows)}.")
    return rows_by_url


def import_review_csv(path, *, agency_files, dry_run=False, store_path=ARTICLE_REVIEW_STORE, source_file=MISUSE_SOURCE_FILE,
                      notebook=None):
    """Validate and merge one exported review CSV into the durable store.

    The store is shared by every notebook. Given the importing notebook, an "unmatched" decision
    is recorded for that notebook only (its ``notebooks`` column), and the association rows of an
    imported article that belong to other notebooks are kept rather than replaced.
    """
    incoming = _read_csv(path)
    by_url = _validate(incoming, agency_files=agency_files, source_file=source_file)
    store_path = Path(store_path)
    existing = _read_csv(store_path) if store_path.is_file() else []
    incoming_urls = set(by_url)
    # Per-URL association/correction/source sets are snapshots. Omitted URLs are unchanged.
    merged = [row for row in existing if row.get("original_source_url", "") not in incoming_urls]
    if notebook is not None:
        keys = set(agency_names_by_key(agency_files))
        merged.extend(row for row in existing if row.get("original_source_url", "") in incoming_urls
                      and not _visible(row, notebook, keys))
    for url, group in by_url.items():
        for row in group:
            if notebook is not None and row["record_type"] == "association" and row["human_decision"] == "unmatched":
                row["notebooks"] = notebook
        merged.extend(group)
    old_map = {_record_key(r): r for r in existing}
    new_map = {_record_key(r): r for r in merged}
    changed = sum(old_map.get(key) != row for key, row in new_map.items())
    unchanged = len(new_map) - changed
    if dry_run:
        return {"imported": changed, "unchanged": unchanged, "articles": len(by_url), "path": store_path}

    store_path.parent.mkdir(parents=True, exist_ok=True)
    if store_path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_dir = CODE_DIR / "tmp" / "article-review-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(store_path, backup_dir / f"{store_path.stem}.{stamp}.bak{store_path.suffix}")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8-sig", newline="", dir=store_path.parent,
                                     prefix=f".{store_path.name}.", delete=False) as stream:
        tmp = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(merged)
    tmp.replace(store_path)
    return {"imported": changed, "unchanged": unchanged, "articles": len(by_url), "path": store_path}


def merge_review_into_input(review_csv, source_file, *, agency_files, backup_dir=None):
    """Merge validated association decisions into an IJ-compatible non-IJ input TSV."""
    source_file = Path(source_file).expanduser().resolve()
    by_url = _validate(_read_csv(review_csv), agency_files=agency_files, source_file=source_file)
    delimiter = "\t" if source_file.suffix.lower() in {".tsv", ".tab"} else ","
    with source_file.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=delimiter)
        fields = list(reader.fieldnames or [])
        source_rows = list(reader)
    if not fields or "original_source_url" not in fields:
        raise ValueError("Input file must have a header including original_source_url.")
    urls = [row.get("original_source_url", "").strip() for row in source_rows]
    if len(urls) != len(set(urls)):
        raise ValueError("Merge mode requires exactly one input row per article URL.")
    if "human_review_json" not in fields:
        fields.append("human_review_json")
    if "human_corrections_json" not in fields:
        fields.append("human_corrections_json")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for row in source_rows:
        url = row.get("original_source_url", "").strip()
        if url not in by_url:
            continue
        associations = [item for item in by_url[url] if item["record_type"] == "association"]
        payload = [{
            "association_id": item["association_id"], "agency_key": item["agency_key"],
            "agency_label": item["agency_label"], "decision": item["human_decision"],
            "reviewer": item["human_reviewer"], "notes": item["human_notes"],
            "reviewed_at": item["reviewed_at"] or now,
        } for item in associations]
        row["human_review_json"] = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        article_corrections = [item for item in by_url[url] if item["record_type"] == "article_correction"]
        incident_corrections = [item for item in by_url[url] if item["record_type"] == "incident_correction"]
        supplements = [item for item in by_url[url] if item["record_type"] == "supplementary_source"]
        row["human_corrections_json"] = json.dumps({
            "article": ({field: article_corrections[0][field] for field in (
                "correction_source_title", "correction_source_url", "correction_notes")}
                if article_corrections else {}),
            "incidents": [{"incident_id": item["incident_id"], "incident_type": item["corrected_incident_type"],
                           "date_display": item["corrected_date_display"], "summary": item["corrected_summary"]}
                          for item in incident_corrections],
            "supplementary_sources": [{"url": item["supplementary_url"], "text": item["supplementary_text"]}
                                      for item in supplements],
        }, ensure_ascii=False, separators=(",", ":"))
    backup_dir = Path(backup_dir or CODE_DIR / "tmp" / "article-review-backups")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = backup_dir / f"{source_file.stem}.{stamp}.bak{source_file.suffix}"
    shutil.copy2(source_file, backup)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8-sig", newline="", dir=source_file.parent,
                                     prefix=f".{source_file.name}.", delete=False) as stream:
        tmp = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(source_rows)
    os.chmod(tmp, source_file.stat().st_mode)
    tmp.replace(source_file)
    return {"articles": len(by_url), "path": source_file, "backup": backup}


def _visible(row, notebook, agency_keys):
    """True when an association row applies to this notebook.

    The review file is shared by every notebook. A row whose ``notebooks`` column is blank
    applies to all of them; otherwise it names the notebooks (separated by ``;``) it applies to.
    A row that picks an agency also applies only where that agency is on the notebook's list.
    """
    if row.get("record_type") != "association":
        return True
    listed = [part.strip() for part in row.get("notebooks", "").split(";") if part.strip()]
    if listed and notebook not in listed:
        return False
    key = row.get("agency_key", "").strip()
    return not key or key in agency_keys


def load_review_overrides(store_path=ARTICLE_REVIEW_STORE, *, notebook=None, agency_files=None):
    """Return stored review rows grouped by URL and record type.

    With a notebook and its agency files, association rows that do not apply to that notebook
    are left out (see ``_visible``); without them every row is returned.
    """
    if not Path(store_path).is_file():
        return {}
    keys = set(agency_names_by_key(agency_files)) if notebook is not None else set()
    grouped: dict[str, dict[str, list[dict[str, str]]]] = {}
    for row in _read_csv(store_path):
        if notebook is not None and not _visible(row, notebook, keys):
            continue
        grouped.setdefault(row.get("original_source_url", ""), {}).setdefault(row.get("record_type", ""), []).append(row)
    return grouped


def _applies_to(scope, incident_id):
    """True when an association's applies_to_incidents is blank (every incident) or lists the incident."""
    ids = [part.strip() for part in str(scope or "").split("|") if part.strip()]
    return not ids or str(incident_id) in ids


def apply_association_overrides(frame, agency_files, store_path=ARTICLE_REVIEW_STORE, notebook=None):
    """Apply explicit URL-level association snapshots to incident rows.

    Unreviewed URLs retain the legacy workflow result. URLs present in the durable
    review store use only accepted association keys found in the agency list.
    """
    grouped = load_review_overrides(store_path, notebook=notebook, agency_files=agency_files)
    if not grouped:
        return frame
    agency_names = agency_names_by_key(agency_files)
    output = []
    for url, source_group in frame.groupby("original_source_url", sort=False, dropna=False):
        url = str(url)
        override = grouped.get(url, {})
        associations = override.get("association", [])
        if not associations:
            output.extend(source_group.to_dict("records"))
            continue
        accepted = []
        for row in associations:
            decision, _ = normalize_decision(row.get("human_decision"), row.get("human_notes"))
            if decision != "accepted":
                continue
            key = row.get("agency_key", "")
            if key in agency_names:
                accepted.append((key, agency_names[key], row))
        for incident in source_group.to_dict("records"):
            applicable = [item for item in accepted
                          if _applies_to(item[2].get("applies_to_incidents", ""), incident.get("incident_id"))]
            if not applicable:
                updated = dict(incident)
                updated["matched_department"] = ""
                updated["matched_state_code"] = ""
                updated["matched_agency_key"] = ""
                updated["review_status"] = "Human-reviewed; no accepted agency association"
                output.append(updated)
            else:
                for key, label, association in applicable:
                    state, agency = key.split("|", 1)
                    updated = dict(incident)
                    updated["matched_department"] = label
                    updated["matched_state_code"] = state
                    updated["matched_agency_key"] = agency
                    updated["review_status"] = "Accepted by human reviewer"
                    updated["review_confidence"] = ""
                    updated["human_reviewer"] = association.get("human_reviewer", "")
                    updated["human_confidence"] = ""
                    output.append(updated)
    return pd.DataFrame(output)


def apply_article_corrections(frame, store_path=ARTICLE_REVIEW_STORE):
    """Add effective report display fields without changing IJ source columns."""
    grouped = load_review_overrides(store_path)
    result = frame.copy()
    for target, source in [("report_source_title", "source_title"),
                           ("report_source_url", "original_source_url"),
                           ("report_incident_type", "incident_type"),
                           ("report_summary", "summary")]:
        result[target] = result[source]
    result["report_date_display"] = ""
    result["report_supplementary_sources"] = "[]"
    result["correction_notes"] = ""
    for url, data in grouped.items():
        mask = result.original_source_url.eq(url)
        if not mask.any():
            continue
        article = data.get("article_correction", [])
        if article:
            correction = article[0]
            for target, field in [("report_source_title", "correction_source_title"),
                                  ("report_source_url", "correction_source_url"),
                                  ("correction_notes", "correction_notes")]:
                value = correction.get(field, "").strip()
                if value:
                    result.loc[mask, target] = value
        supplements = [{"url": r["supplementary_url"], "text": r["supplementary_text"]}
                       for r in data.get("supplementary_source", [])]
        if supplements:
            import json
            result.loc[mask, "report_supplementary_sources"] = json.dumps(supplements, ensure_ascii=False)
        for correction in data.get("incident_correction", []):
            incident_mask = mask & result.incident_id.astype(str).eq(correction.get("incident_id", ""))
            if not incident_mask.any():
                continue
            for target, field, source in [
                ("report_incident_type", "corrected_incident_type", "incident_type"),
                ("report_summary", "corrected_summary", "summary"),
            ]:
                value = correction.get(field, "").strip()
                if value:
                    result.loc[incident_mask, target] = value
            date_value = correction.get("corrected_date_display", "").strip()
            if date_value:
                result.loc[incident_mask, "report_date_display"] = date_value
    return result
