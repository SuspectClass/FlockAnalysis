"""Small, reviewable calculations and plots for the story notebook."""
import re
import html
import json
from pathlib import Path

import pandas as pd

from .agreements import STATES, identity
from .config import CODE_DIR

BLUE = '#27658A'
GOLD = '#A66B13'
GRAY = '#66717D'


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


def classify_agencies(outside_agencies, supplemental_agencies):
    """Join reviewed geography by exact department name, inferring other states.

    The supplemental file is authoritative for listed departments. For an
    unlisted department, state is inferred from its exported label. The report
    assumes every Oakland County label in the data is listed; an unlisted
    Michigan department is consequently grouped outside Oakland County.
    """
    required = {'department_name', 'county', 'state', 'jurisdiction'}
    missing = required - set(supplemental_agencies.columns)
    if missing:
        raise ValueError(f'Supplemental agency data is missing columns: {sorted(missing)}')
    if supplemental_agencies.department_name.duplicated().any():
        raise ValueError('Supplemental department_name values must be unique')
    reviewed = supplemental_agencies.set_index('department_name').to_dict('index')
    rows = []
    for row in outside_agencies.itertuples(index=False):
        record = reviewed.get(row.org_name.strip())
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
        elif code == 'MI' and not county:
            county_group = 'Outside Oakland County by assumption'
        elif code == 'MI' and county == 'Oakland':
            county_group = 'Oakland County: reviewed'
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
                "Oakland County" if county_group == "Oakland County: reviewed" else
                "State-wide" if jurisdiction == 'statewide' else
                "Other Michigan agencies"
            ),
        })
    return pd.DataFrame(rows)


def comparison_share_chart(novi_search_count, outside_agency_search_count):
    """Pie chart of recorded search counts, with Novi's share called out."""
    import matplotlib.pyplot as plt
    total_recorded_search_count = int(novi_search_count) + int(outside_agency_search_count)
    novi_search_share_pct = novi_search_count / total_recorded_search_count
    outside_agency_search_share_pct = outside_agency_search_count / total_recorded_search_count
    fig, ax = plt.subplots(figsize=(8, 5.2), layout="constrained")
    wedges, _ = ax.pie([novi_search_count, outside_agency_search_count], startangle=90,
        colors=[GOLD, BLUE], wedgeprops={"edgecolor": "white", "linewidth": 1})
    ax.set_title("Figure 3. Share of recorded searches in the matched August comparison")
    ax.legend(wedges,
        [f"Novi users: {novi_search_count:,} ({novi_search_share_pct:.3%})",
         f"Other agencies: {outside_agency_search_count:,} ({outside_agency_search_share_pct:.3%})"],
        loc="lower center", bbox_to_anchor=(.5, -.08), frameon=False)
    ax.text(0, 0, f"{total_recorded_search_count:,}\nrecorded searches", ha="center", va="center",
            fontsize=12, fontweight="bold")
    ax.annotate("Novi slice is too small to see at this scale", xy=(.02, .05),
        xytext=(-1.2, .65), arrowprops={"arrowstyle": "->", "color": GOLD},
        color=GOLD, fontweight="bold")
    return fig


def novi_activity_chart(daily_activity):
    """Daily Novi-user searches in the configured primary comparison window."""
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.ticker import StrMethodFormatter
    part = daily_activity
    fig, ax = plt.subplots(figsize=(11, 4.8), layout="constrained")
    ax.plot(part.local_date, part.rows, color=GOLD, marker="o", markersize=3)
    ax.set(title="Figure 1. Daily searches recorded by Novi users · August 1–27",
           ylabel="Recorded searches", ylim=(0, None))
    ax.grid(axis="y", alpha=.2)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_xlim(pd.Timestamp("2026-08-01"), pd.Timestamp("2026-08-27"))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.set_xlabel("America/Detroit date")
    return fig


def novi_reason_summary(detail, top_n=10):
    """Top Novi reason categories plus immigration-related categories, if outside the top ten."""
    reasons = detail.reason.fillna("").astype(str).str.split(" - ", n=1).str[0].str.strip()
    counts = reasons[reasons.ne("")].value_counts()
    selected = counts.head(top_n)
    immigration = counts[counts.index.to_series().str.contains("immigration", case=False, na=False)]
    selected = pd.concat([selected, immigration[~immigration.index.isin(selected.index)]])
    return selected.rename_axis("reason_category").rename("searches").reset_index()


def novi_reason_chart(summary):
    import matplotlib.pyplot as plt
    data = summary.sort_values("searches", ascending=True)
    fig, ax = plt.subplots(figsize=(11, max(3, .44 * len(data) + 1.6)), layout="constrained")
    bars = ax.barh(data.reason_category, data.searches, color=BLUE)
    ax.bar_label(bars, labels=[f"{count:,}" for count in data.searches], padding=4)
    ax.set(title="Figure 2. Most common recorded Novi search reasons",
           xlabel="Recorded searches")
    ax.grid(axis="x", alpha=.18)
    ax.set_axisbelow(True)
    return fig


def approvals_chart(share_actors):
    AUTO_APPROVED_LABEL = "Auto-approved"
    MANUAL_APPROVED_LABEL = "Manual Approval"

    import matplotlib.pyplot as plt
    creates = share_actors[share_actors.event_type.eq("create")].copy()
    if "actor_type" not in creates:
        creates["actor_type"] = creates.actor.map(
            lambda value: AUTO_APPROVED_LABEL if value == "Auto-approved" else MANUAL_APPROVED_LABEL
        )
    grouped = creates.groupby("actor_type", as_index=False).rows.sum()
    total = int(grouped.rows.sum())
    colors_by_actor = {AUTO_APPROVED_LABEL: GOLD, MANUAL_APPROVED_LABEL: BLUE}
    colors = [colors_by_actor.get(label, GRAY) for label in grouped.actor_type]
    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    wedges, _ = ax.pie(
        grouped.rows,
        colors=colors,
        startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1},
    )
    legend_labels = [
        f"{label}: {int(count):,} ({int(count) / total:.1%})"
        for label, count in zip(grouped.actor_type, grouped.rows)
    ]
    ax.legend(wedges, legend_labels, title="Approval Type",
              loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    ax.set_title("Figure 6. Novi Flock Agency Approvals March 30–September 28, 2026")
    ax.set_aspect("equal")
    return fig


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


def share_access_timeline(data):
    """Plot the already reconstructed access timeline without reclassifying it."""
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.ticker import StrMethodFormatter

    order = data.columns.tolist()
    fig, ax = plt.subplots(figsize=(11, 5.4), layout="constrained")
    ax.stackplot(data.index, *(data[name].to_numpy() for name in order), labels=order,
                 colors=["#8B929A", BLUE, GOLD], alpha=.92)
    ax.set_title("Figure 5. Agencies with Novi Flock Access")
    ax.set_ylabel("Agency Count")
    ax.set_xlabel("Date")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.grid(axis="y", alpha=.2)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False)

    return fig


def state_charts(known, mi, other_states, unknown, counts):
    """Plot supplied state and jurisdiction totals without recomputing them."""
    import matplotlib.pyplot as plt
    colors = [GOLD, '#8B929A', BLUE]
    fig, axes = plt.subplots(1, 3, figsize=(18, 6), layout="constrained",
        gridspec_kw={"width_ratios": [1.35, 1, 1]})
    top = known.head(12).sort_values("search_rows")
    marks = axes[0].barh(top.state_group, top.search_rows, color=BLUE)
    axes[0].bar_label(marks, labels=[f"{x:,}" for x in top.search_rows], padding=3, fontsize=9)
    axes[0].set(title="Outside searches by agency state label · top 12",
        xlabel="Recorded searches (agency home state, not search location)")
    axes[0].grid(axis="x", alpha=.18); axes[0].set_axisbelow(True)
    wedges, _ = axes[1].pie([mi, other_states], startangle=90, colors=[GOLD, BLUE],
        wedgeprops={"edgecolor": "white", "linewidth": 1})
    classified = mi + other_states
    axes[1].set_title("Michigan vs other identified states")
    axes[1].legend(wedges,
        [f"Michigan: {mi:,} ({mi/classified:.1%})",
         f"Other identified states: {other_states:,} ({other_states/classified:.1%})"],
        loc="lower center", bbox_to_anchor=(.5, -.12), frameon=False)
    axes[1].text(0, 0, f"{classified:,}\nstate-identified searches", ha="center", va="center",
        fontsize=10, fontweight="bold")
    wedges2, _ = axes[2].pie(counts.tolist(), startangle=90, colors=colors,
        wedgeprops={"edgecolor": "white", "linewidth": 1})
    mi_total = int(counts.sum())
    axes[2].set_title("Michigan searches by agency jurisdiction")
    axes[2].legend(wedges2,
        [f"{label}: {value:,} ({value/mi_total:.1%})" if mi_total else f"{label}: 0"
         for label, value in counts.items()],
        loc="lower center", bbox_to_anchor=(.5, -.12), frameon=False)
    axes[2].text(0, 0, f"{mi_total:,}\nMichigan searches", ha="center", va="center",
        fontsize=10, fontweight="bold")
    fig.suptitle(f"Figure 5. Agency home location · {unknown:,} searches have unknown, multistate, or federal labels", fontweight="bold")
    return fig


def article_appendix(articles, outward_agencies):
    """One row per accepted outward-sharing agency, with search and source detail."""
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
        links = []
        for url, url_group in article_urls.groupby("original_source_url", sort=False):
            item = url_group.iloc[0]
            title_value = getattr(item, "report_source_title", item.source_title)
            source_url = getattr(item, "report_source_url", url) or url
            title = html.escape(str(title_value), quote=True)
            safe_url = html.escape(str(source_url), quote=True)
            incident_type_col = "report_incident_type" if "report_incident_type" in url_group else "incident_type"
            summary_col = "report_summary" if "report_summary" in url_group else "summary"
            entries = []
            incident_groups = (url_group.groupby(
                [incident_type_col, "report_date_display", "date_raw", summary_col], dropna=False, sort=False)
                .agg(incident_count=("incident_id", "nunique"))
                .reset_index())
            for incident in incident_groups.itertuples(index=False):
                summary_value = getattr(incident, summary_col)
                summary = "" if pd.isna(summary_value) else html.escape(str(summary_value), quote=True)
                raw_date = incident.date_raw
                date = "" if pd.isna(incident.report_date_display) else str(incident.report_date_display).strip()
                if not date and pd.notna(raw_date) and str(raw_date).strip():
                    parsed_date = pd.to_datetime(raw_date, errors="coerce")
                    if pd.notna(parsed_date):
                        date = parsed_date.strftime("%B %Y")
                if str(url) == "https://www.msn.com/en-us/news/other/gbi-arrests-former-polk-county-police-officer-for-allegedly-misusing-flock-camera-system/ar-AA29CxTW":
                    summary = html.escape(
                        "A former Polk County officer with task-force access to Cedartown’s Flock system was accused of using it for non-law-enforcement purposes.",
                        quote=True,
                    )
                category = str(getattr(incident, incident_type_col)).strip()
                count = int(incident.incident_count)
                count_label = f"{count} reported incidents" if count > 1 else ""
                details = " · ".join(value for value in (count_label, category, date) if value)
                entries.append(" — ".join(value for value in (details, summary) if value))
            supplementary = []
            if "report_supplementary_sources" in url_group:
                import json
                try:
                    supplementary = json.loads(item.report_supplementary_sources or "[]")
                except (TypeError, json.JSONDecodeError):
                    supplementary = []
            for description in entries:
                extra = "".join(
                    f' <a class="supplementary-source" href="{html.escape(str(source.get("url", "")), quote=True)}">'
                    f'{html.escape(str(source.get("text", "Supplementary source")), quote=True)}</a>'
                    for source in supplementary if source.get("url") and source.get("text"))
                links.append(f'<a href="{safe_url}">{title}</a>' + (f' — {description}' if description else '') + extra)
        agency_rows = outward_agencies[outward_agencies.matched_department.astype(str).str.strip().eq(department)]
        search_rows = (int(pd.to_numeric(agency_rows.august_search_rows, errors="coerce").max())
                       if len(agency_rows) and "august_search_rows" in agency_rows else 0)
        rows.append({
            "matched_department": department,
            "incident_count": int(group.incident_id.nunique()),
            "august_search_rows": search_rows,
            "distinct_article_count": int(article_urls.original_source_url.nunique()),
            "article_titles_urls_and_review": "<br>".join(links) or "No accepted source URL in review data",
        })
    return pd.DataFrame(rows)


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
    target = f"markdown-template:{tag}"
    for cell in notebook.get("cells", []):
        if target in cell.get("metadata", {}).get("tags", []):
            source = "".join(cell.get("source", []))
            return source.format_map(values or {})
    raise KeyError(f"No Markdown cell tagged {target!r} in {notebook_path}")


def misuse_direction_summary(detail):
    """Summarize accepted IJ matches for outward and bidirectional sharing only."""
    rows = []
    for label, mask in [
        ("Novi sharing outward", detail.outgoing.astype(bool)),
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
