"""Where a project's IJ files live inside its data directory.

Each project keeps its IJ work in an ``ij`` subdirectory of its data directory, except the
review file, which every project shares: ``<data root>/ij/ij_review.csv``, beside the project
directories. A decision made for one project then carries to the others. The commands find every
file by name:

    inputs   ij_alpr_abuse.csv              our scrape of IJ's database (versioned outside git)
             agencies.txt                   one Flock organization name per line
             ij_agent_results.csv           agent recommendations (optional)
    shared   ../ij/ij_review.csv            the review file: every decision and correction
    derived  ij_agency_candidates.csv       candidate agencies for each incident
             ij_review_queue.tsv            the articles that need a person
             review/                        the review page and its queue
             ij_flock_matches.csv           incident to Flock agency, for sharing
             ij_corrections.csv             corrections to IJ's data, for sharing
"""
from pathlib import Path

IJ_SUBDIR = 'ij'
IJ_INCIDENTS_NAME = 'ij_alpr_abuse.csv'
REVIEW_NAME = 'ij_review'


def shared_review_file(data_dir):
    """The review file shared by every project: ``ij/ij_review.csv`` beside the project data directories."""
    return Path(data_dir).expanduser().resolve().parent / IJ_SUBDIR / f'{REVIEW_NAME}.csv'


class IjPaths:
    """The files of one project's IJ work, from its data directory."""

    def __init__(self, data_dir):
        self.directory = Path(data_dir).expanduser() / IJ_SUBDIR
        self.notebook = Path(data_dir).expanduser().resolve().name  # names this project in the shared review file
        self.agencies = self.directory / 'agencies.txt'
        self.agent_results = self.directory / 'ij_agent_results.csv'
        self.review_file = shared_review_file(data_dir)
        self.candidates = self.directory / 'ij_agency_candidates.csv'
        self.queue = self.directory / f'{REVIEW_NAME}_queue.tsv'
        self.review_dir = self.directory / 'review'
        self.matches = self.directory / 'ij_flock_matches.csv'
        self.corrections = self.directory / 'ij_corrections.csv'

    @property
    def incidents(self):
        """The project's IJ export; fail if it is missing."""
        path = self.directory / IJ_INCIDENTS_NAME
        if not path.is_file():
            raise FileNotFoundError(f'Missing {path}: save the IJ export there.')
        return path
