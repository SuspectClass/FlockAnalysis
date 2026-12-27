"""The report definitions in config/reports.toml."""

# Taken from DataNotebookTemplate 0fadcf2 (`report_entries`, there in src/notebook_project/config.py).


def report_entries(config: dict) -> list[dict]:
    """The report definitions in a parsed registry, each with its `id`.

    A report is a table named by its id, `[reports.analysis-1]`, which is how `[locations.<name>]` is written. The
    earlier form, a `[[reports]]` list whose entries hold an `id`, is still read, for now: a capture saved a copy of
    the file as it was then, and `verify` and `compare` rebuild it. Remove it once no such capture is left.
    """
    reports = config["reports"]
    if isinstance(reports, list):
        return reports
    entries = []
    for name, table in reports.items():
        if table.get("id", name) != name:
            raise ValueError(f"Report {name!r} has a different id: {table['id']!r}")
        entries.append({**table, "id": name})
    return entries
