#!/usr/bin/env python3
"""Build the standalone multi-agency IJ article-review page."""
import csv
import hashlib
import json
from pathlib import Path

from flock.agreements import STATES, identity
from flock.article_review import load_review_overrides, normalize_decision

CODE = Path(__file__).resolve().parents[1]
EXPORTS = CODE.parent / "exports/novi-analysis"
SOURCE = EXPORTS / "misuse_article_review.tsv"
SNAPSHOT = CODE.parent / "data/novi/SharedNetworks_2026_October_5.csv"
DETAIL = EXPORTS / "misuse_shared_agency_detail.tsv"
OUT_CSV = EXPORTS / "article-agency-review.csv"
OUT_HTML = EXPORTS / "article-agency-review.html"
TEMPLATE = Path(__file__).with_name("article_review_page.html")
FIELDS = [
    "schema_version", "original_source_url", "source_title", "incident_ids",
    "incident_details", "locations", "candidate_names", "has_allowed_novi_agency",
    "summaries", "association_id", "agency_key", "agency_label",
    "article_named_agency", "association_status", "agent_confidence",
    "agent_evidence", "human_decision", "human_confidence", "human_evidence",
    "human_notes", "human_reviewer", "reviewed_at", "base_revision",
    "correction_source_title", "correction_source_url", "correction_notes",
    "incident_corrections_json", "supplementary_sources_json",
    "review_revision", "correction_revision",
]


def read_rows(path, delimiter):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def json_for_script(value):
    return (json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")
            .replace(">", "\\u003e").replace("&", "\\u0026"))


def main():
    articles = read_rows(SOURCE, "\t")
    incidents = read_rows(EXPORTS / "misuse_reports_joined.tsv", "\t")
    incident_details = {}
    for item in incidents:
        incident_details.setdefault(item.get("original_source_url", ""), []).append({
            "incident_id": item.get("incident_id", ""),
            "date_display": item.get("date_display", ""),
            "date_raw": item.get("date_raw", ""),
            "incident_type": item.get("incident_type", ""),
            "summary": item.get("summary", ""),
        })
    detail = read_rows(DETAIL, "\t")
    allow = {}
    for row in detail:
        if row.get("outgoing", "").casefold() == "true":
            state, agency = row.get("snapshot_state_code", ""), row.get("snapshot_agency_key", "")
            if state and agency:
                allow[f"{state}|{agency}"] = row.get("organization_name", "").strip()
    if not allow:
        for row in read_rows(SNAPSHOT, ","):
            if "Novi MI PD" in row.get("Networks I'm Sharing", ""):
                state, agency = identity(row.get("Organization Name", ""))
                if state and agency:
                    allow[f"{state}|{agency}"] = row["Organization Name"].strip()

    overrides = load_review_overrides()
    result = []
    for article in articles:
        url = article.get("original_source_url", "").strip()
        if not url:
            continue
        details = incident_details.get(url, [])
        state, _ = identity(article.get("source_title", ""))
        candidates = [x.strip() for x in article.get("candidate_names", "").split(" | ") if x.strip()]
        recs = [x.strip() for x in article.get("reviewed_department", "").split(" | ") if x.strip()]

        def allowed_name(name):
            code, key = identity(name, STATES.get(state, None))
            return f"{code}|{key}" in allow if code and key else False

        has_allowed = any(allowed_name(name) for name in candidates + recs)
        saved = overrides.get(url, {})
        article_corrections = saved.get("article_correction", [])
        article_correction = article_corrections[0] if article_corrections else {}
        incident_corrections = {
            row.get("incident_id", ""): {
                "incident_type": row.get("corrected_incident_type", ""),
                "date_display": row.get("corrected_date_display", ""),
                "summary": row.get("corrected_summary", ""),
            }
            for row in saved.get("incident_correction", [])
        }
        supplements = [{"url": row.get("supplementary_url", ""),
                        "text": row.get("supplementary_text", "")}
                       for row in saved.get("supplementary_source", [])]
        review_revision = hashlib.sha256(json.dumps(
            saved.get("association", []), sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16] if saved.get("association") else ""
        correction_rows = (article_corrections + saved.get("incident_correction", []) + saved.get("supplementary_source", []))
        correction_revision = hashlib.sha256(json.dumps(
            correction_rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16] if correction_rows else ""

        def base_row(association):
            row = {
                "schema_version": "1", "original_source_url": url,
                "source_title": article.get("source_title", ""),
                "incident_ids": article.get("incident_ids", ""),
                "incident_details": json.dumps(details, ensure_ascii=False),
                "locations": article.get("locations", ""),
                "candidate_names": article.get("candidate_names", ""),
                "has_allowed_novi_agency": str(has_allowed).lower(),
                "summaries": article.get("summaries", ""),
                "agent_confidence": article.get("review_confidence", ""),
                "agent_evidence": article.get("review_evidence", "") or article.get("review_note", ""),
                "correction_source_title": article_correction.get("correction_source_title", ""),
                "correction_source_url": article_correction.get("correction_source_url", ""),
                "correction_notes": article_correction.get("correction_notes", ""),
                "incident_corrections_json": json.dumps(incident_corrections, ensure_ascii=False),
                "supplementary_sources_json": json.dumps(supplements, ensure_ascii=False),
                "review_revision": review_revision,
                "correction_revision": correction_revision,
            }
            row.update(association)
            return row

        stored_associations = saved.get("association", [])
        if stored_associations:
            for saved_row in stored_associations:
                decision, notes = normalize_decision(
                    saved_row.get("human_decision", "pending"), saved_row.get("human_notes", ""))
                result.append(base_row({
                    "association_id": saved_row.get("association_id", ""),
                    "agency_key": saved_row.get("agency_key", ""),
                    "agency_label": saved_row.get("agency_label", ""),
                    "article_named_agency": "",
                    "association_status": decision,
                    "human_decision": decision,
                    "human_confidence": saved_row.get("human_confidence", ""),
                    "human_evidence": saved_row.get("human_evidence", ""),
                    "human_notes": notes,
                    "human_reviewer": saved_row.get("human_reviewer", ""),
                    "reviewed_at": saved_row.get("reviewed_at", ""),
                    "base_revision": saved_row.get("base_revision", "0"),
                }))
            continue

        if recs:
            for rec in recs:
                code, key = identity(rec, STATES.get(state, None))
                agency_key = f"{code}|{key}" if code and key else ""
                label = allow.get(agency_key, "")
                is_allowed = bool(label)
                result.append(base_row({
                    "association_id": f"{url}#{agency_key or 'outside:' + key}",
                    "agency_key": agency_key if is_allowed else "",
                    "agency_label": label,
                    "article_named_agency": rec,
                    "association_status": "pending" if is_allowed else "outside_allowlist",
                    "human_decision": "pending" if is_allowed else "unmatched",
                    "human_confidence": "", "human_evidence": "", "human_notes": "",
                    "human_reviewer": "", "reviewed_at": "", "base_revision": "0",
                }))
        else:
            result.append(base_row({
                "association_id": f"{url}#unmatched", "agency_key": "", "agency_label": "",
                "article_named_agency": "", "association_status": "pending",
                "human_decision": "pending", "human_confidence": "",
                "human_evidence": "", "human_notes": "", "human_reviewer": "",
                "reviewed_at": "", "base_revision": "0",
            }))

    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(result)
    page = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/", json_for_script(result))
    page = page.replace("/*__AGENCIES__*/", json_for_script([{"key": k, "label": v} for k, v in sorted(allow.items())]))
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"Wrote {len(articles)} articles as {len(result)} article-agency rows")
    print(f"Allowlist: {len(allow)} keyed agencies")
    print(f"CSV: {OUT_CSV}")
    print(f"HTML: {OUT_HTML}")


if __name__ == "__main__":
    main()
