"""pdflock: rebuild Flock's CSV exports from the PDFs a department returned them as."""
from .flock import FlockPdf
from .saginaw_twp import SaginawTownship

LOCALITIES = {cls.locality: cls for cls in (SaginawTownship,)}

__all__ = ["FlockPdf", "SaginawTownship", "LOCALITIES"]
