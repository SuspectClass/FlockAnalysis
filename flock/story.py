"""Reusable calculations and transformations for the story notebook."""
import re
import json
from pathlib import Path

import pandas as pd

from .agency_names import STATES, identity, normalize_agency_name
from .config import CODE_DIR

def format_percent_without_rounding_to_0_or_100(fraction: float, min_decimals: int = 0) -> str:
    """A fraction as a percentage for report text, with enough decimals that it never reads as 100% or 0% unless it is.

    `fraction` is a number from 0 to 1 (for example, outside searches divided by all searches). `min_decimals` is the fewest
    decimals to show: 0 gives ``98%``; a fraction of 0.9993 would round to ``100%``, so it gives ``99.9%``. A fraction
    that is exactly 0 or 1 prints as ``0%`` or ``100%``. At most six decimals are tried.
    """
    if fraction <= 0 or fraction >= 1:
        return f'{fraction:.{min_decimals}%}'
    for decimals in range(min_decimals, 7):
        label = f'{fraction:.{decimals}%}'
        if label not in ('0%', '100%') and float(label.rstrip('%')) not in (0.0, 100.0):
            return label
    return f'{fraction:.6%}'


def state_for_agency_label(label):
    """Resolve only a state stated in the label; ambiguous labels stay unknown."""
    value = str(label).strip()
    codes = re.findall(r"\b(?:" + "|".join(STATES) + r")\b", value.upper())
    # In names such as “Michigan City IN PD”, the terminal state abbreviation
    # is stronger evidence than the word Michigan in the municipality name.
    if len(set(codes)) == 1:
        code = codes[0]
        return code, STATES[code], "State abbreviation in agency label"
    full_names = [code for code, name in STATES.items()
                  if re.search(r"\b" + re.escape(name) + r"\b", value, flags=re.I)]
    if len(set(full_names)) == 1 and not codes:
        code = full_names[0]
        return code, STATES[code], "State name in agency label"
    if len(set(codes)) > 1 or len(set(full_names)) > 1:
        return "", "Unknown / multistate / federal", "Ambiguous or multiple state signals"
    return "", "Unknown / multistate / federal", "No state resolved from agency label"


def classify_agencies(outside_agencies, supplemental_agencies, home_county):
    """Join reviewed geography by exact department name, inferring other states.

    The supplemental file is authoritative for listed departments. For an
    unlisted department, state is inferred from its exported label. The file can
    list agencies of several counties, and `home_county` (the county name as the
    file spells it, without "County") picks the one the report is about. An
    agency whose jurisdiction crosses a county line lists each county, separated
    by `;`, and counts as in the home county if any of them is. The
    report assumes every home-county label in the data is listed; any other
    Michigan department, listed or not, is grouped outside the home county.
    """
    home_group = f'{home_county} County: reviewed'
    required = {'department_name', 'county', 'state', 'jurisdiction'}
    missing = required - set(supplemental_agencies.columns)
    if missing:
        raise ValueError(f'Supplemental agency data is missing columns: {sorted(missing)}')
    supplemental_agencies = supplemental_agencies.assign(
        department_name=supplemental_agencies.department_name.map(normalize_agency_name))
    # A department listed twice under one name (for example once with a trailing space) counts once when the rows agree.
    supplemental_agencies = supplemental_agencies.drop_duplicates()
    if supplemental_agencies.department_name.duplicated().any():
        raise ValueError('Supplemental department_name values must be unique, or the rows for one name must agree')
    reviewed = supplemental_agencies.set_index('department_name').to_dict('index')
    rows = []
    for row in outside_agencies.itertuples(index=False):
        record = reviewed.get(normalize_agency_name(row.org_name))
        if record is None:
            code, state, basis = state_for_agency_label(row.org_name)
            county = ''
            jurisdiction = ''
        else:
            code = str(record['state']).strip().upper()
            county = str(record['county']).strip()
            jurisdiction = str(record['jurisdiction']).strip().lower()
            state = STATES.get(code, 'Unknown / multistate / federal')
            basis = 'Supplemental agency data'
        if code == 'MI' and jurisdiction == 'statewide':
            county_group = 'Michigan: county not classified'
        elif code == 'MI' and home_county in [part.strip() for part in county.split(';')]:
            county_group = home_group
        elif code == 'MI':
            county_group = f'Outside {home_county} County by assumption'
        else:
            county_group = 'Not applicable' if code else 'Unknown'
        rows.append({
            "org_name": row.org_name,
            "rows": int(row.rows),
            "state_code": code,
            "state_group": state,
            "classification_basis": basis,
            "county": county,
            "county_group": county_group,
            "michigan_jurisdiction_group": (
                "Not Michigan" if code != "MI" else
                f"{home_county} County" if county_group == home_group else
                "State-wide" if jurisdiction == 'statewide' else
                "Other Michigan agencies"
            ),
        })
    return pd.DataFrame(rows)


def novi_reason_summary(detail, top_n=10):
    """Top Novi reason categories plus immigration-related categories, if outside the top ten."""
    reasons = detail.reason.fillna("").astype(str).str.split(" - ", n=1).str[0].str.strip()
    counts = reasons[reasons.ne("")].value_counts()
    selected = counts.head(top_n)
    immigration = counts[counts.index.to_series().str.contains("immigration", case=False, na=False)]
    selected = pd.concat([selected, immigration[~immigration.index.isin(selected.index)]])
    return selected.rename_axis("reason_category").rename("searches").reset_index()


def reconstruct_access(events, final_agencies, *, auto_actor, auto_label,
                       named_label, preexisting_label, category_order):
    """Reconstruct end-of-day access and per-agency history from prepared events.

    Events must already be filtered to the study network, have nonblank
    recipient_key values, and be sorted by local timestamp and event ID.
    Snapshot agencies absent from events and recipients first seen in a delete
    are assumed preexisting. A delete removes access on that day. The first
    create determines the pathway unless the agency is assumed preexisting.
    Inputs are not mutated; no files are loaded and no figure is created.
    """
    event_agencies = set(events.recipient_key)
    unobserved_final_agencies = final_agencies - event_agencies

    first_event_type = events.groupby("recipient_key", sort=False).event_type.first()
    delete_only_agencies = set(first_event_type[first_event_type.eq("delete")].index)
    preexisting = unobserved_final_agencies | delete_only_agencies

    creates = events[events.event_type.eq("create")].drop_duplicates("recipient_key", keep="first")
    approval_path = {
        row.recipient_key: (
            auto_label if str(row.user).strip() == auto_actor
            else named_label
        )
        for row in creates.itertuples()
    }
    approval_path.update({agency: preexisting_label for agency in preexisting})

    active = set(preexisting)
    order = list(category_order)
    first_day = events.event_at_local.min().normalize()
    last_day = events.event_at_local.max().normalize()
    event_days = {day: frame for day, frame in events.groupby(events.event_at_local.dt.normalize(), sort=True)}
    dates = pd.date_range(first_day, last_day, freq="D")
    counts = []
    for day in dates:
        for row in event_days.get(day, pd.DataFrame()).itertuples():
            agency = row.recipient_key
            if row.event_type == "create":
                active.add(agency)
            elif row.event_type == "delete":
                active.discard(agency)
        counts.append({category: sum(approval_path.get(agency) == category for agency in active)
                       for category in order})

    data = pd.DataFrame(counts, index=dates).reindex(columns=order, fill_value=0)
    history = pd.DataFrame([
        dict(recipient_key=agency, first_event_type=first_event_type.get(agency),
             in_final_snapshot=agency in final_agencies,
             assumed_preexisting=agency in preexisting,
             approval_path=approval_path.get(agency))
        for agency in sorted(event_agencies | final_agencies)
    ])
    return data, history


def article_records(articles, outward_agencies, *, summary_overrides=None):
    """Return accepted IJ incident details as structured agency/article rows."""
    summary_overrides = summary_overrides or {}
    departments = sorted(set(outward_agencies.matched_department.dropna().astype(str).str.strip()))
    source = articles.copy()
    source["matched_department"] = source.matched_department.fillna("").astype(str).str.strip()
    rows = []
    for department in departments:
        # A single snapshot identity can have multiple accepted department labels;
        # misuse_detail_from_csv joins those labels with " | ".
        department_names = {name.strip() for name in department.split(" | ") if name.strip()}
        group = source[source.matched_department.isin(department_names)].copy()
        if group.empty or group.incident_id.nunique() == 0:
            continue
        group = group.drop_duplicates(["matched_department", "original_source_url", "incident_id"])
        article_urls = group[group.original_source_url.notna() &
                             group.original_source_url.astype(str).str.strip().ne("")]
        article_rows = []
        for url, url_group in article_urls.groupby("original_source_url", sort=False):
            item = url_group.iloc[0]
            title_value = getattr(item, "report_source_title", item.source_title)
            source_url = getattr(item, "report_source_url", url) or url
            incident_type_col = "report_incident_type" if "report_incident_type" in url_group else "incident_type"
            summary_col = "report_summary" if "report_summary" in url_group else "summary"
            article_url_rows = []
            incident_groups = (url_group.groupby(
                [incident_type_col, "report_date_display", "date_raw", summary_col], dropna=False, sort=False)
                .agg(incident_count=("incident_id", "nunique"))
                .reset_index())
            for incident in incident_groups.itertuples(index=False):
                summary_value = getattr(incident, summary_col)
                summary = "" if pd.isna(summary_value) else str(summary_value)
                raw_date = incident.date_raw
                date = "" if pd.isna(incident.report_date_display) else str(incident.report_date_display).strip()
                if not date and pd.notna(raw_date) and str(raw_date).strip():
                    parsed_date = pd.to_datetime(raw_date, errors="coerce")
                    if pd.notna(parsed_date):
                        date = parsed_date.strftime("%B %Y")
                if str(url) in summary_overrides:
                    summary = summary_overrides[str(url)]
                category = str(getattr(incident, incident_type_col)).strip()
                count = int(incident.incident_count)
                article_url_rows.append({
                    "matched_department": department,
                    "source_title": str(title_value),
                    "source_url": str(source_url),
                    "incident_type": category,
                    "report_date": date,
                    "summary": summary,
                    "incident_count": count,
                    "supplementary_sources": [],
                })
            supplementary = []
            if "report_supplementary_sources" in url_group:
                import json
                try:
                    supplementary = json.loads(item.report_supplementary_sources or "[]")
                except (TypeError, json.JSONDecodeError):
                    supplementary = []
            for row in article_url_rows:
                row["supplementary_sources"] = [
                    {"url": str(source["url"]), "text": str(source.get("text", "Supplementary source"))}
                    for source in supplementary if source.get("url") and source.get("text")
                ]
            article_rows.extend(article_url_rows)
        agency_rows = outward_agencies[outward_agencies.matched_department.astype(str).str.strip().eq(department)]
        search_rows = (int(pd.to_numeric(agency_rows.august_search_rows, errors="coerce").max())
                       if len(agency_rows) and "august_search_rows" in agency_rows else 0)
        incident_count = int(group.incident_id.nunique())
        if not article_rows:
            article_rows.append({
                "matched_department": department,
                "source_title": "",
                "source_url": "",
                "incident_type": "",
                "report_date": "",
                "summary": "No accepted source URL in review data",
                "incident_count": incident_count,
                "supplementary_sources": [],
            })
        for row in article_rows:
            row["agency_incident_count"] = incident_count
            row["august_search_rows"] = search_rows
            row["distinct_article_count"] = int(article_urls.original_source_url.nunique())
        rows.extend(article_rows)
    return pd.DataFrame(rows)


def parse_markdown_sections(markdown_text: str) -> list[tuple[str, str]]:
    """Return level-two Markdown headings paired with their section bodies.

    Text before the first ``## `` heading is ignored. Each body continues to
    the next level-two heading or the end of the source text.
    """
    sections = []
    current_title = None
    current_lines: list[str] = []
    for line in markdown_text.splitlines():
        if line.startswith("## "):
            if current_title is not None:
                sections.append((current_title, "\n".join(current_lines).strip()))
            current_title = line[3:].strip()
            current_lines = []
        elif current_title is not None:
            current_lines.append(line)
    if current_title is not None:
        sections.append((current_title, "\n".join(current_lines).strip()))
    return sections


def misuse_detail_from_csv(accepted_articles, sharing_snapshot, agency_activity):
    """Attach accepted identities and audit-derived counts to the outward snapshot."""
    matches = accepted_articles.copy()
    grouped = (matches.groupby(['matched_state_code', 'matched_agency_key'], as_index=False)
        .agg(matched_department=('matched_department', lambda x: ' | '.join(sorted(set(x.dropna().astype(str).str.strip()) - {''}))),
             misuse_incident_rows=('incident_id', 'nunique'),
             misuse_source_urls=('original_source_url', 'nunique')))
    grouped = grouped.merge(agency_activity, on=['matched_state_code', 'matched_agency_key'],
                            how='left', validate='one_to_one')
    detail = sharing_snapshot.loc[sharing_snapshot.outgoing.astype(bool)].copy()
    if 'snapshot_state_code' not in detail or 'snapshot_agency_key' not in detail:
        identities = [identity(name, '') for name in detail.organization_name]
        detail['snapshot_state_code'] = [value[0] for value in identities]
        detail['snapshot_agency_key'] = [value[1] for value in identities]
    detail = detail.merge(grouped, left_on=['snapshot_state_code', 'snapshot_agency_key'],
                          right_on=['matched_state_code', 'matched_agency_key'], how='left',
                          validate='one_to_one')
    has_incidents = detail.misuse_incident_rows.fillna(0).gt(0)
    detail.loc[has_incidents, 'matched_department'] = detail.loc[has_incidents, 'organization_name']
    for column in ['misuse_incident_rows', 'misuse_source_urls', 'august_search_rows', 'august_immigration_rows']:
        detail[column] = pd.to_numeric(detail[column], errors='coerce').fillna(0).astype(int)
    return detail




def notebook_markdown_template(tag, values=None, notebook_path=None):
    """Read and expand an editable Markdown template from this notebook."""
    if notebook_path is None:
        notebook_path = CODE_DIR / "novi_flock_data_analysis.ipynb"
    notebook = json.loads(Path(notebook_path).read_text(encoding="utf-8"))
    from .report_contract import validate_templates
    import nbformat
    validate_templates(nbformat.from_dict(notebook))
    target = f"markdown-template:{tag}"
    for cell in notebook.get("cells", []):
        if target in cell.get("metadata", {}).get("tags", []):
            source = "".join(cell.get("source", []))
            return source.format_map(values or {})
    raise KeyError(f"No Markdown cell tagged {target!r} in {notebook_path}")


def misuse_direction_summary(detail, locality_name):
    """Summarize accepted IJ matches for outward and bidirectional sharing only (the outward group is named for the locality)."""
    rows = []
    for label, mask in [
        (f"{locality_name} sharing outward", detail.outgoing.astype(bool)),
        ("Both directions", detail.outgoing.astype(bool) & detail.incoming.astype(bool)),
    ]:
        group = detail.loc[mask].copy()
        matched = pd.to_numeric(group.misuse_incident_rows, errors="coerce").fillna(0).gt(0)
        incident_group = group.loc[matched]
        rows.append({
            "relationship_group": label,
            "snapshot_agencies": len(group),
            "agencies_with_accepted_incidents": int(matched.sum()),
            "accepted_incident_records": int(pd.to_numeric(incident_group.misuse_incident_rows, errors="coerce").fillna(0).sum()),
            "source_article_urls": int(pd.to_numeric(incident_group.misuse_source_urls, errors="coerce").fillna(0).sum()),
            "august_search_rows": int(pd.to_numeric(incident_group.august_search_rows, errors="coerce").fillna(0).sum()),
            "august_immigration_rows": int(pd.to_numeric(incident_group.august_immigration_rows, errors="coerce").fillna(0).sum()),
        })
    return pd.DataFrame(rows)


def fmt_pct(numerator, denominator):
    return f"{numerator / denominator:.1%}" if denominator else "not available"
