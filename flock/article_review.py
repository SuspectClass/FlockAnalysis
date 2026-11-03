"""Durable import and application of standalone article-review exports."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from .agreements import identity
from .config import BASE_DIR, DATASET_FILES, EXPORTS_DIR

CODE_DIR = Path(__file__).resolve().parents[1]
ARTICLE_REVIEW_STORE = BASE_DIR / "data" / "ij_article_review_overrides.csv"
MISUSE_SOURCE_FILE = BASE_DIR / "data" / "ij_alpr_abuse_all_2026_10_27.csv"
FIELDS = [
    "record_type", "original_source_url", "incident_id", "association_id",
    "agency_key", "agency_label", "human_decision", "human_confidence",
    "human_evidence", "human_notes", "human_reviewer", "reviewed_at",
    "base_revision", "correction_source_title", "correction_source_url",
    "correction_notes", "corrected_incident_type", "corrected_date_display",
    "corrected_summary", "supplementary_url", "supplementary_text",
    "supplementary_source_count",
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
        return kind, url, row.get("association_id", "")
    if kind == "incident_correction":
        return kind, url, row.get("incident_id", "")
    if kind == "supplementary_source":
        return kind, url, row.get("supplementary_url", "")
    return kind, url


def _read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _known_articles():
    frame = pd.read_csv(MISUSE_SOURCE_FILE, encoding="utf-8-sig", dtype=str).fillna("")
    urls = set(frame.original_source_url.str.strip())
    incidents = {}
    for row in frame[["original_source_url", "incident_id"]].to_dict("records"):
        incidents.setdefault(row["original_source_url"].strip(), set()).add(row["incident_id"].strip())
    return urls, incidents


def _allowed_agencies():
    frame = pd.read_csv(DATASET_FILES["shared_networks"], encoding="utf-8-sig", dtype=str).fillna("")
    outgoing = frame.loc[frame["Networks I'm Sharing"].str.contains("Novi MI PD", regex=False)]
    allowed = {}
    for name in outgoing["Organization Name"]:
        state, key = identity(name)
        if state and key:
            allowed[f"{state}|{key}"] = name.strip()
    return allowed


def _validate(rows):
    if not rows:
        raise ValueError("Review CSV contains no rows.")
    known_urls, incidents = _known_articles()
    allowed = _allowed_agencies()
    seen = set()
    rows_by_url = {}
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
            if agency_key and agency_key not in allowed:
                raise ValueError(f"Row {line}: agency key is not in Novi's outward-sharing list: {agency_key}.")
            if decision == "unmatched" and agency_key:
                raise ValueError(f"Row {line}: unmatched rows must not select an agency key.")
            if decision == "accepted":
                if not agency_key:
                    raise ValueError(f"Row {line}: accepted associations require an allowed agency key.")
                if not row["human_reviewer"].strip():
                    raise ValueError(f"Row {line}: accepted associations require a reviewer.")
            if agency_key:
                row["agency_label"] = allowed[agency_key]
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


def import_review_csv(path, *, dry_run=False, store_path=ARTICLE_REVIEW_STORE):
    """Validate and merge one exported review CSV into the durable store."""
    incoming = _read_csv(path)
    by_url = _validate(incoming)
    store_path = Path(store_path)
    existing = _read_csv(store_path) if store_path.is_file() else []
    incoming_urls = set(by_url)
    # Per-URL association/correction/source sets are snapshots. Omitted URLs are unchanged.
    merged = [row for row in existing if row.get("original_source_url", "") not in incoming_urls]
    for url, group in by_url.items():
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


def load_review_overrides(store_path=ARTICLE_REVIEW_STORE):
    """Return stored review rows grouped by URL and record type."""
    if not Path(store_path).is_file():
        return {}
    grouped = {}
    for row in _read_csv(store_path):
        grouped.setdefault(row.get("original_source_url", ""), {}).setdefault(row.get("record_type", ""), []).append(row)
    return grouped


def apply_association_overrides(frame, store_path=ARTICLE_REVIEW_STORE):
    """Apply explicit URL-level association snapshots to incident rows.

    Unreviewed URLs retain the legacy workflow result. URLs present in the durable
    review store use only accepted, allowed association keys.
    """
    grouped = load_review_overrides(store_path)
    if not grouped:
        return frame
    allowed = _allowed_agencies()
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
            if key in allowed:
                accepted.append((key, allowed[key], row))
        for incident in source_group.to_dict("records"):
            if not accepted:
                updated = dict(incident)
                updated["matched_department"] = ""
                updated["matched_state_code"] = ""
                updated["matched_agency_key"] = ""
                updated["review_status"] = "Human-reviewed; no accepted Novi agency association"
                output.append(updated)
            else:
                for key, label, association in accepted:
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
