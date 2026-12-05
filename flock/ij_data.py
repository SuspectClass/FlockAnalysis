"""Locate a project's IJ files inside its data directory.

Each project keeps its own copy of the IJ files in an ``ij`` subdirectory of its
data directory, so the data directory is standalone:

    <data-dir>/ij/ij_alpr_abuse_all_<date>.csv     the saved IJ database export
    <data-dir>/ij/ij_article_review_overrides.csv  the review decisions and corrections

The subdirectory also keeps the files out of any ``<data-dir>/*.csv`` redaction glob.
"""
from pathlib import Path

IJ_SUBDIR = 'ij'
IJ_INCIDENTS_GLOB = 'ij_alpr_abuse_all_*.csv'
IJ_REVIEW_STORE_NAME = 'ij_article_review_overrides.csv'


def ij_dir(data_dir):
    """Return the directory holding a project's IJ files."""
    return Path(data_dir).expanduser() / IJ_SUBDIR


def ij_incidents_file(data_dir):
    """Return the project's single saved IJ export; fail if there is none or more than one."""
    directory = ij_dir(data_dir)
    found = sorted(directory.glob(IJ_INCIDENTS_GLOB))
    if len(found) != 1:
        listing = ', '.join(path.name for path in found) or 'none'
        raise ValueError(
            f'Expected exactly one {IJ_INCIDENTS_GLOB} in {directory}; found {listing}.')
    return found[0]


def ij_review_store(data_dir):
    """Return the path of the project's review store; it need not exist yet."""
    return ij_dir(data_dir) / IJ_REVIEW_STORE_NAME
