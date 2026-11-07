#!/usr/bin/env python3
"""Build a local HTML review page for redaction hits and no-hit audit samples.

The page includes selected original text so it contains public-record content
and possible PII. Keep it local and do not publish it. Statuses and notes remain
in the browser until explicitly exported; the export contains identifiers and
decisions only, not source text.
"""

from __future__ import annotations

import argparse
import csv
import html
import random
from pathlib import Path

from flock.redaction import DETAIL_FIELD, DOB_CUE, Redactor

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = WORKSPACE_ROOT / "tmp" / "redaction-review.html"
SEED = 20261109
FREE_TEXT_TYPES = {
    "PERSON", "ADDRESS", "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "US_ITIN",
    "US_PASSPORT", "US_DRIVER_LICENSE", "CREDIT_CARD", "DATE_TIME_IN_REASON",
}


def detail_bounds(text: str, span_start: int, span_end: int) -> tuple[str, int, int]:
    matches = list(DETAIL_FIELD.finditer(text))
    if not matches:
        return "Entity Details", 0, len(text)
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if match.end() <= span_start < end or match.end() <= span_end <= end:
            return match.group(1).strip(), match.end(), end
    return "preamble", 0, matches[0].start()


def highlighted(text: str, start: int, end: int, *, masked: bool = False) -> str:
    before = html.escape(text[:start])
    mark = html.escape("[REDACTED]" if masked else text[start:end])
    after = html.escape(text[end:])
    return f"{before}<mark>{mark}</mark>{after}"


def event_findings(redactor: Redactor, event_file: Path) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    with event_file.open(newline="", encoding="utf-8-sig") as source:
        for row_number, row in enumerate(csv.DictReader(source), 1):
            text = row.get("Entity Details", "") or ""
            entity_type = row.get("Entity Type", "") or ""
            spans = redactor.event_detail_spans(text, entity_type=entity_type)
            unique = sorted({(a, b, kind, field) for a, b, kind, field in spans if kind in {"PERSON", "ADDRESS"}})
            for start, end, kind, field in unique:
                field_name, field_start, field_end = detail_bounds(text, start, end)
                if field_name.casefold() == "reason" and kind == "PERSON":
                    cue_window = text[max(field_start, start - 80):min(field_end, end + 80)]
                    if DOB_CUE.search(cue_window):
                        continue
                begin = max(field_start, start - 100)
                finish = min(field_end, end + 100)
                snippet = text[begin:finish]
                local_start, local_end = start - begin, end - begin
                findings.append({
                    "group": "flagged",
                    "source": event_file.name,
                    "row": str(row_number),
                    "record_type": row.get("Entity Type", "") or "",
                    "event_type": row.get("Event Type", "") or "",
                    "field": field_name or field,
                    "category": kind,
                    "reason": "Review the proposed removal. OK means the hit should be redacted; Oops means it should remain.",
                    "original": highlighted(snippet, local_start, local_end),
                    "proposed": highlighted(snippet, local_start, local_end, masked=True),
                })
    return findings


def sample_rows(path: Path, count: int, rng: random.Random) -> list[tuple[int, dict[str, str]]]:
    reservoir: list[tuple[int, dict[str, str]]] = []
    seen = 0
    with path.open(newline="", encoding="utf-8-sig") as source:
        for row_number, row in enumerate(csv.DictReader(source), 1):
            seen += 1
            item = (row_number, row)
            if len(reservoir) < count:
                reservoir.append(item)
            else:
                slot = rng.randrange(seen)
                if slot < count:
                    reservoir[slot] = item
    return reservoir


def get_column(row: dict[str, str], wanted: str) -> tuple[str | None, str]:
    key = next((column for column in row if column.strip().casefold() == wanted.casefold()), None)
    return key, (row.get(key) or "") if key else ""


def has_free_text_hit(redactor: Redactor, row: dict[str, str]) -> bool:
    for column_name in ("Reason", "Text Prompt"):
        _, text = get_column(row, column_name)
        if not text.strip():
            continue
        mode = "dob_context" if column_name in {"Reason", "Text Prompt"} else "none"
        if any(kind in FREE_TEXT_TYPES for kind in redactor.redact_text(text, field=column_name, date_mode=mode).counts):
            return True
    return False


def control_findings(redactor: Redactor, audit_files: list[Path], sample_size: int,
                     reservoir_size: int) -> list[dict[str, str]]:
    rng = random.Random(SEED)
    cards: list[dict[str, str]] = []
    for path in audit_files:
        candidates = sample_rows(path, max(reservoir_size, sample_size), rng)
        controls: list[tuple[int, dict[str, str]]] = []
        for row_number, row in candidates:
            if not any(get_column(row, column)[1].strip() for column in ("Reason", "Text Prompt")):
                continue
            if not has_free_text_hit(redactor, row):
                controls.append((row_number, row))
        if len(controls) < sample_size:
            raise RuntimeError(
                f"Only {len(controls)} no-hit rows available from {path.name}; "
                "increase the reservoir size in the review builder."
            )
        controls = rng.sample(controls, sample_size)
        for row_number, row in controls:
            row_id_key, row_id = get_column(row, "ID")
            text_parts: list[str] = []
            for column in ("Reason", "Text Prompt"):
                _, text = get_column(row, column)
                if text.strip():
                    text_parts.append(f"{column}:\n{text}")
            shown = "\n\n".join(text_parts)
            escaped = html.escape(shown)
            cards.append({
                "group": "unflagged",
                "source": path.name,
                "row": str(row_number),
                "record_type": f"record ID {row_id}" if row_id_key and row_id else "",
                "event_type": "",
                "field": "Reason / Text Prompt",
                "category": "No free-text hit",
                "reason": "Inspect the original text for target PII the detectors may have missed. OK means none found; Oops means something should be redacted.",
                "original": escaped if escaped else "<em>No non-empty free-text fields</em>",
                "proposed": escaped if escaped else "<em>No non-empty free-text fields</em>",
            })
    return cards


def render_card(index: int, item: dict[str, str]) -> str:
    identifier = f"{item['group'][0].upper()}-{index:04d}"
    is_flagged = item["group"] == "flagged"
    if not is_flagged:
        metadata = " · ".join(filter(None, [item["source"], f"row {item['row']}", item["record_type"]]))
        return f"""
    <article class="card control-card" id="{identifier}" data-id="{identifier}" data-group="unflagged">
      <div class="control-head"><div><strong>{identifier}</strong><span class="meta">{html.escape(metadata)}</span></div>
      <label class="status-label">Status <select class="status" aria-label="Status for {identifier}">
        <option value="unreviewed">unreviewed</option><option value="OK">OK</option><option value="Oops">Oops</option>
      </select></label></div>
      <pre class="control-text">{item['original']}</pre>
    </article>
    """
    metadata = " · ".join(filter(None, [
        item["source"], f"row {item['row']}", item["record_type"], item["event_type"],
        item["field"], item["category"],
    ]))
    return f"""
    <article class="card" id="{identifier}" data-id="{identifier}" data-group="{item['group']}">
      <div class="card-head"><div><span class="badge {item['group']}">{'Flagged hit' if is_flagged else 'Unflagged sample'}</span>
      <h2>{identifier}</h2><p class="meta">{html.escape(metadata)}</p></div>
      <label class="status-label">Status
        <select class="status" aria-label="Status for {identifier}">
          <option value="unreviewed">unreviewed</option><option value="OK">OK</option><option value="Oops">Oops</option>
        </select>
      </label></div>
      <div class="columns"><section><h3>Original</h3><pre>{item['original']}</pre></section>
      <section><h3>Proposed</h3><pre>{item['proposed']}</pre></section></div>
      <label class="notes-label">Notes <textarea class="notes" rows="1" placeholder="Optional"></textarea></label>
    </article>
    """


def build_html(items: list[dict[str, str]]) -> str:
    indexed = list(enumerate(items, 1))
    flagged_items = [(i, item) for i, item in indexed if item["group"] == "flagged"]
    control_items = [(i, item) for i, item in indexed if item["group"] != "flagged"]
    flagged = len(flagged_items)
    controls = len(control_items)
    flagged_cards = "\n".join(render_card(i, item) for i, item in flagged_items)
    control_cards = "\n".join(render_card(i, item) for i, item in control_items)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Redaction review</title><style>
:root{{--ink:#202b36;--muted:#596877;--line:#d8e0e7;--blue:#174f77;--bg:#f4f7f9;--hit:#ffe4a8;}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
header{{background:#fff;border-bottom:1px solid var(--line);padding:10px max(20px,calc((100vw - 1180px)/2));position:sticky;top:0;z-index:2}}
h1{{font-size:1.2rem;margin:0}}header p{{margin:2px 0;color:var(--muted);font-size:.88rem}}.toolbar{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:6px}}
input,select,button,textarea{{font:inherit}}input[type=search]{{padding:8px 10px;border:1px solid var(--line);border-radius:6px;min-width:240px}}
button{{background:var(--blue);color:#fff;border:0;border-radius:6px;padding:9px 13px;cursor:pointer}}button.secondary{{background:#465665}}
main{{max-width:1180px;margin:10px auto;padding:0 16px}}.summary{{font-weight:600;margin:8px 0}}
.card{{background:#fff;border:1px solid var(--line);border-radius:5px;margin:4px 0;padding:5px 7px;box-shadow:0 1px 2px #1e344411}}
.card[data-status="Oops"]{{border:2px solid #b3261e}}.card[data-status="OK"]{{border-left:6px solid #34805c}}
.card-head{{display:flex;justify-content:space-between;gap:10px;align-items:center}}h2{{display:inline;font-size:.95rem;margin:0 6px}}.meta{{color:var(--muted);font-size:.8rem;margin:2px 0;overflow-wrap:anywhere}}
.badge{{font-size:.75rem;text-transform:uppercase;letter-spacing:.04em;padding:3px 7px;border-radius:99px}}.badge.flagged{{background:#fff0c9}}.badge.unflagged{{background:#dcecf7}}
.status-label{{white-space:nowrap;font-weight:600;font-size:.82rem}}.status{{display:block;padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:#fff;font-size:.85rem}}
.columns{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}section{{min-width:0}}h3{{font-size:.8rem;margin:3px 0}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f7f9fb;border:1px solid var(--line);border-radius:4px;padding:6px;margin:0}}
.control-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 8px}}.control-head{{display:flex;justify-content:space-between;align-items:center;gap:8px}}.control-head .meta{{display:block;font-size:.73rem}}.control-head strong{{font-size:.88rem}}.control-text{{font-size:.84rem;max-height:none}}
mark{{background:var(--hit);padding:1px 2px;border-radius:2px}}.notes-label{{display:block;margin-top:4px;font-weight:600;font-size:.78rem}}textarea{{display:block;width:100%;margin-top:2px;border:1px solid var(--line);border-radius:4px;padding:4px;resize:vertical}}
.hidden{{display:none!important}}.privacy{{font-size:.83rem;background:#fff8e6;padding:8px 10px;border-radius:6px;max-width:1180px}}
@media(max-width:760px){{header{{position:static;padding:10px}}.columns,.control-grid{{grid-template-columns:1fr}}.card-head{{align-items:flex-start;flex-direction:column}}}}
</style></head><body>
<header><h1>Redaction review <span class="summary">{flagged} flagged · {controls} controls</span></h1>
<p>Flagged: OK = redact; Oops = keep. Controls: OK = no PII missed; Oops = missed PII. Staff user fields are pseudonymized automatically.</p>
<p class="privacy">Local page with source text; keep private. Statuses autosave. Export includes decisions only.</p>
<div class="toolbar"><input id="search" type="search" placeholder="Filter by ID, file, row, field, or type">
<label>Show <select id="status-filter"><option value="all">all statuses</option><option value="unreviewed">unreviewed</option><option value="OK">OK</option><option value="Oops">Oops</option></select></label>
<button id="export">Export decisions JSON</button><button class="secondary" id="clear">Clear saved decisions</button>
<span id="progress" class="summary"></span></div></header>
<main><section><h2>Flagged examples</h2>
{flagged_cards}</section>
<section id="control-samples"><h2>Unflagged audit-text samples ({controls})</h2><div class="control-grid">
{control_cards}</div></section></main>
<script>
const KEY='flock-redaction-review-v6';
let reviewState={{}};
function persist(){{const data={{}};document.querySelectorAll('.card').forEach(card=>{{const note=card.querySelector('.notes');data[card.dataset.id]={{status:card.querySelector('.status').value,notes:note?note.value:''}}}});reviewState=data;try{{localStorage.setItem(KEY,JSON.stringify(data))}}catch{{}}update()}}
function restore(){{try{{reviewState=JSON.parse(localStorage.getItem(KEY)||'{{}}')}}catch{{reviewState={{}}}}document.querySelectorAll('.card').forEach(card=>{{const v=reviewState[card.dataset.id];if(v){{card.querySelector('.status').value=v.status||'unreviewed';const note=card.querySelector('.notes');if(note)note.value=v.notes||''}}}});update()}}
function update(){{let done=0,total=0;const filter=document.getElementById('status-filter').value;const q=document.getElementById('search').value.toLowerCase();document.querySelectorAll('.card').forEach(card=>{{const status=card.querySelector('.status').value;card.dataset.status=status;total++;if(status!=='unreviewed')done++;const matchStatus=filter==='all'||status===filter;const matchText=!q||card.innerText.toLowerCase().includes(q);card.classList.toggle('hidden',!(matchStatus&&matchText))}});document.getElementById('progress').textContent=`Reviewed ${{done}} / ${{total}}`;}}
document.querySelectorAll('.status,.notes').forEach(el=>el.addEventListener('change',persist));document.querySelectorAll('.notes').forEach(el=>el.addEventListener('input',persist));
document.getElementById('status-filter').addEventListener('change',update);document.getElementById('search').addEventListener('input',update);
document.getElementById('export').addEventListener('click',()=>{{const blob=new Blob([JSON.stringify(reviewState,null,2)],{{type:'application/json'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='redaction-review-decisions.json';a.click();URL.revokeObjectURL(a.href)}});
document.getElementById('clear').addEventListener('click',()=>{{if(confirm('Clear all saved review statuses and notes?')){{reviewState={{}};try{{localStorage.removeItem(KEY)}}catch{{}}restore()}}}});restore();
</script></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-file", required=True, type=Path,
                        help="CSV containing Entity Details and Entity Type fields.")
    parser.add_argument("--audit-file", action="append", required=True, type=Path,
                        help="Audit CSV to sample for missed detections; repeat per file.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--unflagged-per-export", type=int, default=25)
    parser.add_argument("--reservoir-size", type=int, default=400)
    parser.add_argument("--overwrite", action="store_true", help="replace an existing review page")
    args = parser.parse_args()
    if args.reservoir_size < args.unflagged_per_export:
        parser.error("--reservoir-size must be at least --unflagged-per-export")
    if args.output.exists() and not args.overwrite:
        parser.error(f"output already exists: {args.output}")
    redactor = Redactor.create()
    flagged = event_findings(redactor, args.event_file)
    controls = control_findings(redactor, args.audit_file,
                                args.unflagged_per_export, args.reservoir_size)
    items = flagged + controls
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_html(items), encoding="utf-8")
    print(f"review page: {args.output}")
    print(f"flagged name/address examples: {len(flagged)}")
    print(f"random unflagged text examples: {len(controls)} ({args.unflagged_per_export} per audit export)")
    print(f"random seed: {SEED}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
