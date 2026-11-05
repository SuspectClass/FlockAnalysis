"""Shared Matplotlib defaults and palette for notebook figures."""
from pathlib import Path
import re

from IPython.display import display
import matplotlib.pyplot as plt

BLUE = '#27658A'
GOLD = '#A66B13'
GRAY = '#66717D'


class FigureManager:
    """Number, save, display, and close a notebook figure."""

    def __init__(self, export_dir):
        self.export_dir = Path(export_dir)
        self.number = 0

    def render(self, fig, name):
        """Add the next figure number, then save and display by semantic name."""
        self.number += 1
        title_artist = fig._suptitle or next(
            (axis.title for axis in fig.axes if axis.get_title()), None)
        if title_artist is None:
            raise ValueError(f'Figure {name!r} has no title to number')
        title = re.sub(r'^Figure\s+\d+\.\s*', '', title_artist.get_text())
        title_artist.set_text(f'Figure {self.number}. {title}')
        image_name = f'{name}.png'
        fig.savefig(self.export_dir / image_name, bbox_inches='tight')
        display(fig, metadata={'filename': image_name})
        plt.close(fig)


def style():
    plt.rcParams.update({
        'figure.figsize': (11, 5),
        'figure.dpi': 120,
        'savefig.dpi': 180,
        'font.size': 11,
        'axes.titlesize': 14,
        'axes.titleweight': 'bold',
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.grid': False,
        'figure.facecolor': 'white',
        'axes.facecolor': 'white',
    })
