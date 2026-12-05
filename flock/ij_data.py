"""Where a project's IJ files live inside its data directory.

Each project keeps all of its IJ work in an ``ij`` subdirectory of its data directory,
so the data directory is standalone. The commands find every file here by name:

    inputs   ij_alpr_abuse_all_<date>.csv   the saved IJ database export (exactly one)
             agencies.txt                   one Flock organization name per line
             ij_agent_results.csv           agent recommendations (optional)
    kept     ij_review.csv                  the review file: every decision and correction
    derived  ij_agency_candidates.csv       candidate agencies for each incident
             ij_review_queue.tsv            the articles that need a person
             review/                        the review page and its queue
             ij_flock_matches.csv           incident to Flock agency, for sharing
             ij_corrections.csv             corrections to IJ's data, for sharing
"""
from pathlib import Path

IJ_SUBDIR = 'ij'
IJ_INCIDENTS_GLOB = 'ij_alpr_abuse_all_*.csv'
REVIEW_NAME = 'ij_review'


class IjPaths:
    """The files of one project's IJ work, from its data directory."""

    def __init__(self, data_dir):
        self.directory = Path(data_dir).expanduser() / IJ_SUBDIR
        self.agencies = self.directory / 'agencies.txt'
        self.agent_results = self.directory / 'ij_agent_results.csv'
        self.review_file = self.directory / f'{REVIEW_NAME}.csv'
        self.candidates = self.directory / 'ij_agency_candidates.csv'
        self.queue = self.directory / f'{REVIEW_NAME}_queue.tsv'
        self.review_dir = self.directory / 'review'
        self.matches = self.directory / 'ij_flock_matches.csv'
        self.corrections = self.directory / 'ij_corrections.csv'

    @property
    def incidents(self):
        """The project's single saved IJ export; fail if there is none or more than one."""
        found = sorted(self.directory.glob(IJ_INCIDENTS_GLOB))
        if len(found) != 1:
            listing = ', '.join(path.name for path in found) or 'none'
            raise ValueError(
                f'Expected exactly one {IJ_INCIDENTS_GLOB} in {self.directory}; found {listing}.')
        return found[0]
