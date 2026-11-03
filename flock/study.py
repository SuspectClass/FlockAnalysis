"""Shared source-linked audit detail columns used by section-local queries."""

DETAIL_COLUMNS = '''id, source_file, source_record, org_name, name, search_time,
search_at_utc, search_at_local, local_date, reason, "case", case_status,
search_type, networks_searched'''
