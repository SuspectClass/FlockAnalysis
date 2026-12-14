"""Novi report identity and required saved-output/artifact contracts."""
import ast
from pathlib import Path
import re

REPORT_ID = 'novi-analysis'
REPORT_STEM = 'Novi_Flock_Analysis'
PRESENTATION_FILENAME = 'flock_council_highlights.pptx'
OUTPUT_KEY = 'flock_report_v1'
PARAMETERS = ('INCLUDE_COMMENTARY', 'REPRODUCE_PUBLICATION', 'INPUT_DIR', 'OUTPUT_DIR', 'TEMPLATE_NOTEBOOK_PATH')
TEMPLATES = (
    'executive-summary', 'novi-flock-usage-intro', 'comparison-share-note',
    'agency-geography-summary', 'agency-state-summary',
    'novi-immigration-summary', 'ij-risks-summary', 'documentation-requirements',
    'novi-safeguards-commentary', 'sharing-access-overview', 'share-approval-settings',
    'misuse-sharing-summary', '287g-network-context', 'external-agency-commentary',
    'conclusion-and-asks',
)
BLOG_TEMPLATES = ('flock-blog-post',)
ALL_TEMPLATES = (*TEMPLATES, *BLOG_TEMPLATES)
COMMENTARY_TEMPLATES = {'novi-safeguards-commentary', 'external-agency-commentary', 'conclusion-and-asks'}
REPORT_TABLES = ('immigration-agencies', 'oakland-agencies')
FIGURES = {
    'novi_daily_activity': 'Line chart of daily recorded Novi-user searches in the primary local-date window.',
    'novi_search_reasons': 'Horizontal bars showing recorded Novi-user searches by reported reason category.',
    'novi_vs_outside_searches': 'Comparison of recorded Novi-user and outside-agency searches in the matched primary window.',
    'outside_agency_searches_by_state': 'Horizontal bars show outside-agency searches by identified agency home state, with Texas first; agency home location is not search location.',
    'ij_all_report_types': 'Pie chart of all supplied IJ ALPR abuse incidents by reviewed report type, with counts and percentages in the legend.',
    'ij_all_reports_by_month': 'Line chart of supplied IJ ALPR abuse incidents by corrected recorded month in the selected chart window.',
    'ij_novi_access_report_types': 'Pie chart of distinct reviewed IJ incidents associated with agencies in Novi’s outward-sharing snapshot, grouped by incident type, with counts and percentages in the legend.',
    'novi_directive_documentation': 'Recorded Novi searches grouped by whether a case number or reason was present under Directive 581.',
    'sharing_access_timeline': 'Stacked area chart of agencies with Novi Flock access over time by reconstructed approval path.',
    'sharing_approval_actors': 'Pie chart of recorded sharing approvals by automatic or manual approval, with counts and percentages in the legend.',
}
EXPORTED_TABLES = (
    'source_manifest', 'audit_quality', 'cross_log_reconciliation',
    'reconciliation_field_differences', 'network_file_overlap', 'outside_agencies',
    'outside_reasons', 'search_types', 'immigration_agencies', 'immigration_categories',
    'federal_name_matches', 'novi_documentation', 'novi_user_summary', 'event_quality',
    'event_types', 'share_actors', 'sharing_snapshot', 'snapshot_directions',
    'ice_287g_provenance', 'ice_287g_crosswalk', 'ice_287g_sharing_detail',
    'ice_287g_sharing_summary', 'ice_287g_search_summary', 'ice_287g_search_agencies',
    'misuse_shared_agency_summary', 'agency_article_appendix', 'agency_state_breakdown',
    'michigan_agency_ranking', 'novi_reason_summary',
)
REQUIRED_ARTIFACTS = (
    f'{REPORT_STEM}.md', f'{REPORT_STEM}.docx', PRESENTATION_FILENAME,
    'SCHEMAS.md',
    *(f'{name}.tsv' for name in EXPORTED_TABLES),
    *(f'{REPORT_STEM}_files/{name}.png' for name in FIGURES),
)
# The manifest is written last, when the run seals its exports, so only a sealed folder has it.
SEALED_ARTIFACTS = (*REQUIRED_ARTIFACTS, 'manifest.json')


def safe_name(name: str) -> str:
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', name):
        raise ValueError(f'Invalid report output name: {name!r}')
    return name


def validate_artifacts(directory: Path, *, sealed: bool = False) -> None:
    """Require every artifact the report exports; with `sealed`, also the manifest a run writes last."""
    missing = [name for name in (SEALED_ARTIFACTS if sealed else REQUIRED_ARTIFACTS)
               if not (directory / name).is_file() or not (directory / name).stat().st_size]
    if missing:
        raise ValueError(f'Missing or empty required report artifacts: {missing}')


def validate_templates(notebook, *, include_blog=False) -> None:
    seen: set[str] = set()
    for cell in notebook.cells:
        names = [tag.split(':', 1)[1] for tag in cell.metadata.get('tags', [])
                 if tag.startswith('markdown-template:')]
        if not names:
            continue
        if cell.cell_type != 'markdown' or len(names) != 1 or names[0] in seen:
            raise ValueError('Markdown template tags must be unique and belong to Markdown cells')
        if 'report_internal' in cell.metadata.get('tags', []):
            raise ValueError(f'Required report template is internal: {names[0]}')
        seen.add(names[0])
    expected = set(ALL_TEMPLATES if include_blog else TEMPLATES)
    if seen != expected:
        raise ValueError(f'Template inventory differs: missing={expected-seen}, unexpected={seen-expected}')


def validate_parameters(notebook) -> None:
    cells = [cell for cell in notebook.cells if 'parameters' in cell.metadata.get('tags', [])]
    if len(cells) != 1:
        raise ValueError('Require one parameters cell')
    names = []
    for node in ast.parse(cells[0].source).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise ValueError('Parameters must be independent literal defaults')
        ast.literal_eval(node.value)
        names.append(node.targets[0].id)
    if tuple(names) != PARAMETERS:
        raise ValueError('Parameter names/order differ from the report contract')
