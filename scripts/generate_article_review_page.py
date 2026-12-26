#!/usr/bin/env python3
"""Build the standalone multi-agency IJ article-review page."""
import csv
import argparse
import hashlib
import json
from pathlib import Path

from flock.agency_names import identity
from flock.config import EXPORTS_DIR
from flock.article_review import ARTICLE_REVIEW_STORE, agency_names_by_key, load_review_overrides, normalize_decision

CODE = Path(__file__).resolve().parents[1]
EXPORTS = EXPORTS_DIR  # honors NOTEBOOK_PROJECT_ROOT, so a worktree finds the main checkout's exports
SOURCE = EXPORTS / "misuse_article_review.tsv"
DETAIL = EXPORTS / "misuse_shared_agency_detail.tsv"
TEMPLATE = Path(__file__).with_name("article_review_page.html")
FIELDS = [
    "schema_version", "original_source_url", "source_title", "incident_ids",
    "incident_details", "locations", "candidate_names", "in_agency_list",
    "summaries", "association_id", "agency_key", "agency_label",
    "article_named_agency", "association_status", "agent_confidence",
    "agent_evidence", "human_decision", "human_confidence", "human_evidence",
    "human_notes", "human_reviewer", "applies_to_incidents", "reviewed_at", "base_revision",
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
    parser = argparse.ArgumentParser(description="Generate an article review page from an IJ-compatible TSV.")
    parser.add_argument("--input", type=Path, default=SOURCE, help="TSV with one row per article URL (default: IJ review input).")
    parser.add_argument("--review-name", help="Explicit batch name; defaults to the input filename stem.")
    parser.add_argument("--agencies", type=Path, action="append", required=True, metavar="FILE",
                        help="Agency list: one Flock organization name per line, no header. Repeat for several files.")
    parser.add_argument("--review-dir", type=Path, required=True,
                        help="Directory for the review page, queue CSV and (for non-IJ batches) the batch store.")
    parser.add_argument("--store", type=Path, help="Optional durable review store to preload.")
    parser.add_argument("--notebook", help="Show only the store's decisions that apply to this notebook (see flock/article_review.py).")
    parser.add_argument("--no-store", action="store_true", help="Do not preload a durable store; use the input file only.")
    args = parser.parse_args()
    source = args.input.expanduser().resolve()
    name = args.review_name or source.stem
    if not name or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in name):
        parser.error("review name may contain only letters, numbers, hyphens, and underscores")
    review_dir = args.review_dir.resolve()
    review_dir.mkdir(parents=True, exist_ok=True)
    out_csv, out_html = review_dir / f"{name}-review-queue.csv", review_dir / f"{name}.html"
    manifest_path = review_dir / ".review-batches.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    prior_source = manifest.get(name)
    if prior_source and Path(prior_source).resolve() != source:
        parser.error(f"review name {name!r} is already assigned to {prior_source}; choose --review-name")
    if source != SOURCE.resolve() and not prior_source and (out_csv.exists() or out_html.exists()):
        parser.error(f"review outputs already exist for {name!r}; choose --review-name to avoid overwriting another batch")
    articles = read_rows(source, "\t")
    article_urls = [row.get("original_source_url", "").strip() for row in articles]
    if not article_urls or any(not url for url in article_urls):
        raise ValueError(f"Input must contain at least one article and a nonblank original_source_url on every row: {source}")
    if len(article_urls) != len(set(article_urls)):
        raise ValueError(f"Input must contain one row per article URL: {source}")
    incident_path = EXPORTS / "misuse_reports_joined.tsv" if source == SOURCE.resolve() else None
    incidents = read_rows(incident_path, "\t") if incident_path and incident_path.is_file() else []
    incident_details = {}
    for item in incidents:
        incident_details.setdefault(item.get("original_source_url", ""), []).append({
            "incident_id": item.get("incident_id", ""),
            "date_display": item.get("date_display", ""),
            "date_raw": item.get("date_raw", ""),
            "incident_type": item.get("incident_type", ""),
            "summary": item.get("summary", ""),
        })
    allow = agency_names_by_key(args.agencies)

    store = args.store or (ARTICLE_REVIEW_STORE if source == SOURCE.resolve()
                           else review_dir / f"{name}-overrides.csv")
    overrides = {} if args.no_store else load_review_overrides(store, notebook=args.notebook, agency_files=args.agencies)
    human_json = {}
    human_corrections = {}
    for article in articles:
        try:
            for saved_row in json.loads(article.get("human_review_json", "") or "[]"):
                human_json.setdefault(article.get("original_source_url", "").strip(), []).append({
                    **saved_row,
                    "human_decision": saved_row.get("human_decision", saved_row.get("decision", "pending")),
                    "human_reviewer": saved_row.get("human_reviewer", saved_row.get("reviewer", "")),
                    "human_notes": saved_row.get("human_notes", saved_row.get("notes", "")),
                })
            corrections = json.loads(article.get("human_corrections_json", "") or "{}")
            if corrections:
                human_corrections[article.get("original_source_url", "").strip()] = corrections
        except (TypeError, json.JSONDecodeError):
            raise ValueError(f"Invalid human_review_json for {article.get('original_source_url', '')}")
    result = []
    for article in articles:
        url = article.get("original_source_url", "").strip()
        if not url:
            continue
        details = incident_details.get(url, [])
        if not details and article.get("incident_details", "").strip():
            details = json.loads(article["incident_details"])
        candidates = [x.strip() for x in article.get("candidate_names", "").split(" | ") if x.strip()]
        recs = [x.strip() for x in article.get("reviewed_department", "").split(" | ") if x.strip()]

        def allowed_name(name):
            # The article title may contain a state name as an ordinary place
            # word (for example, "Michigan City"). Resolve each agency from
            # its own label so an inferred title state cannot override IN/IL.
            code, key = identity(name)
            return f"{code}|{key}" in allow if code and key else False

        invalid_recs = [name for name in recs if not allowed_name(name)]
        if invalid_recs:
            raise ValueError(f"{url}: proposed agency name(s) are not in the agency list: {', '.join(invalid_recs)}")
        has_allowed = any(allowed_name(name) for name in candidates + recs)
        saved = overrides.get(url, {})
        if not saved and (human_json.get(url) or human_corrections.get(url)):
            saved = {"association": human_json.get(url, [])}
            corrections = human_corrections.get(url, {})
            article_correction = corrections.get("article", {})
            if article_correction:
                saved["article_correction"] = [article_correction]
            saved["incident_correction"] = [{
                "incident_id": item.get("incident_id", ""),
                "corrected_incident_type": item.get("incident_type", ""),
                "corrected_date_display": item.get("date_display", ""),
                "corrected_summary": item.get("summary", ""),
            } for item in corrections.get("incidents", [])]
            saved["supplementary_source"] = [{
                "supplementary_url": item.get("url", ""),
                "supplementary_text": item.get("text", ""),
            } for item in corrections.get("supplementary_sources", [])]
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
                "in_agency_list": str(has_allowed).lower(),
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
                    "applies_to_incidents": saved_row.get("applies_to_incidents", ""),
                    "reviewed_at": saved_row.get("reviewed_at", ""),
                    "base_revision": saved_row.get("base_revision", "0"),
                }))
            continue

        if recs:
            for rec in recs:
                code, key = identity(rec)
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
                    "human_reviewer": "", "applies_to_incidents": "", "reviewed_at": "", "base_revision": "0",
                }))
        else:
            result.append(base_row({
                "association_id": f"{url}#unmatched", "agency_key": "", "agency_label": "",
                "article_named_agency": "", "association_status": "pending",
                "human_decision": "pending", "human_confidence": "",
                "human_evidence": "", "human_notes": "", "human_reviewer": "",
                "applies_to_incidents": "", "reviewed_at": "", "base_revision": "0",
            }))

    with out_csv.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(result)
    page = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/", json_for_script(result))
    page = page.replace("/*__AGENCIES__*/", json_for_script([{"key": k, "label": v} for k, v in sorted(allow.items())]))
    page = page.replace("/*__EXPORT_NAME__*/", json_for_script(f"{name}-changes.csv"))
    page = page.replace("/*__SOURCE_LABEL__*/", json_for_script("IJ" if source == SOURCE.resolve() else "Article source"))
    # Move generated IJ page while retaining browser drafts saved under the previous filename.
    migration = ""
    if source == SOURCE.resolve():
        migration = """try{for(const [oldPrefix,target] of [['article-review-multi-v1:',storageKey],['article-review-corrections-v1:',correctionStorageKey],['article-review-reviewer-v1:',reviewerStorageKey]]){if(!localStorage.getItem(target)){for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k?.startsWith(oldPrefix)&&k.includes('article-agency-review.html')){localStorage.setItem(target,localStorage.getItem(k));break}}}}}catch(e){console.warn('[article-review] could not migrate prior browser drafts',e)}"""
    page = page.replace("/*__MIGRATE_DRAFTS__*/", migration)
    out_html.write_text(page, encoding="utf-8")
    manifest[name] = str(source)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(articles)} articles as {len(result)} article-agency rows")
    print(f"Allowlist: {len(allow)} keyed agencies")
    print(f"CSV: {out_csv}")
    print(f"HTML: {out_html}")


if __name__ == "__main__":
    main()
