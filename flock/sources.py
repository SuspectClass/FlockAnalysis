"""Find a locality's Flock input files by role, from the names Flock gives its exports.

A locality's folder (``data/<slug>/``) holds the FOIA'd exports. Flock names them by kind and, for the
audits, by the dates they cover (``8_1_2026-8_31_2026-<Agency>-Network-Audit.csv``). This module maps a
folder to the table names the analysis reads, so a new locality needs no file list: drop its exports in
a folder and name the folder.

An audit belongs to a window when the dates in its file name overlap the window. Each window must match
exactly one file per role; a locality that supplied several exports for one window combines them into
one CSV first. Zero or several matches fail with the candidates listed, never a guess.
"""
import re
from datetime import date, timedelta
from pathlib import Path

PERIOD = re.compile(r'(?<!\d)(\d{1,2})_(\d{1,2})_(\d{4})-(\d{1,2})_(\d{1,2})_(\d{4})(?!\d)')

# Role -> glob over file names. Organization audits are named "...Organization Audit..." and network
# audits "...Network...Audit..."; neither pattern matches the other.
AUDIT_PATTERNS = {
    'organization_audit': '*Organization*Audit*.csv',
    'network_audit': '*Network*Audit*.csv',
}
SHARED_NETWORKS_PATTERN = '*Shared*Networks*.csv'
EVENT_LOGS_NAME = 'event-logs.csv'


def period(path):
    """The (first day, last day) a Flock audit file name says it covers, or None."""
    match = PERIOD.search(Path(path).name)
    if not match:
        return None
    m1, d1, y1, m2, d2, y2 = map(int, match.groups())
    return date(y1, m1, d1), date(y2, m2, d2)


def window_label(first, last):
    """A date range in words for report text: ``August 1–29, 2026``, ``August 31–September 29, 2026``."""
    if first.year != last.year:
        return f'{first:%B} {first.day}, {first.year}–{last:%B} {last.day}, {last.year}'
    if first.month != last.month:
        return f'{first:%B} {first.day}–{last:%B} {last.day}, {last.year}'
    return f'{first:%B} {first.day}–{last.day}, {last.year}'


def _overlapping(directory, role, start, end):
    """Files of `role` whose name-dated period overlaps [start, end), as dates (end exclusive)."""
    found = []
    for path in sorted(Path(directory).glob(AUDIT_PATTERNS[role])):
        covered = period(path)
        if covered and covered[0] < end and covered[1] >= start:
            found.append(path)
    return found


def _only(candidates, what, directory):
    if len(candidates) != 1:
        found = ', '.join(p.name for p in candidates) or 'none'
        raise FileNotFoundError(
            f'Expected exactly one {what} under {directory}; found {len(candidates)} ({found}). '
            'Combine multiple exports for one window into a single CSV.')
    return candidates[0]


def discover(directory, *, study, supplemental):
    """The analysis's tables for the folder `directory`: {table name: path}.

    `study` and `supplemental` are (start, exclusive end) ISO dates. The table names keep their
    historical form: ``network_august`` is the network audit for the study window and
    ``network_september`` the one for the supplemental window.
    """
    directory = Path(directory)
    s_start, s_end = (date.fromisoformat(d) for d in study)
    p_start, p_end = (date.fromisoformat(d) for d in supplemental)
    return {
        'organization_audit': _only(_overlapping(directory, 'organization_audit', s_start, s_end),
                                    f'organization audit overlapping {s_start}..{s_end - timedelta(days=1)}', directory),
        'network_august': _only(_overlapping(directory, 'network_audit', s_start, s_end),
                                f'network audit overlapping {s_start}..{s_end - timedelta(days=1)}', directory),
        'network_september': _only(_overlapping(directory, 'network_audit', p_start, p_end),
                                   f'network audit overlapping {p_start}..{p_end - timedelta(days=1)}', directory),
        'shared_networks': _only(sorted(directory.glob(SHARED_NETWORKS_PATTERN)), 'shared-networks snapshot', directory),
        'event_logs': _only([p for p in [directory / EVENT_LOGS_NAME] if p.is_file()], EVENT_LOGS_NAME, directory),
    }


def extra_audits(directory, used):
    """The audit exports in `directory` that `discover` did not assign to a window: {table name: path}.

    A locality that supplied more months than the study and supplemental windows (Saginaw's October
    exports, say) still wants them read. Each takes the name ``<role>_<year>_<month>`` of the month its
    file name starts in, so the tables of an unusual locality are as predictable as the usual ones.
    """
    taken = {Path(p) for p in used}
    found: dict[str, Path] = {}
    for role, pattern in AUDIT_PATTERNS.items():
        for path in sorted(Path(directory).glob(pattern)):
            covered = period(path)
            if path in taken or covered is None:
                continue
            name = f'{role}_{covered[0].year}_{covered[0].month:02d}'
            if name in found:
                raise FileNotFoundError(f'More than one {role} export starts in {covered[0]:%B %Y}: '
                                        f'{found[name].name}, {path.name}. Combine them into a single CSV.')
            found[name] = path
    return found
