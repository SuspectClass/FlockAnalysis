"""Shared Matplotlib defaults and palette for notebook figures."""
from pathlib import Path
import re
import shutil

from IPython.display import Image, display
import matplotlib.pyplot as plt
from .report_contract import OUTPUT_KEY, safe_name

BLUE = '#27658A'
GOLD = '#A66B13'
GRAY = '#66717D'


class FigureManager:
    """Number, save, display, and close a notebook figure."""

    def __init__(self, export_dir):
        self.export_dir = Path(export_dir)
        self.unnumbered_dir = self.export_dir / 'figures-unnumbered'
        self.number = 0  # the highest figure number handed out
        self.numbers: dict[str, int] = {}  # a figure keeps its number when its cell is rerun
        self.names: set[str] = set()

    def render(self, fig, name, *, alt_text, numbered=True, row=None):
        """Add the next figure number, then save and display by semantic name. `alt_text` describes the figure for
        readers who cannot see it; it is given here, beside the plot.

        A figure with `numbered=False` keeps its own title and takes no number, and is saved and shown exactly as
        drawn, at the size the notebook gave it. Figures that share a `row` name and follow one another in the report
        sit side by side in one row."""
        safe_name(name)
        if not isinstance(alt_text, str) or not alt_text.strip():
            raise ValueError(f'Missing alt text for figure {name!r}')
        payload = {'kind': 'figure', 'name': name, 'alt': alt_text}
        if row is not None:
            payload['row'] = safe_name(row)
        if not numbered:
            self.unnumbered_dir.mkdir(parents=True, exist_ok=True)
            path = self.unnumbered_dir / f'{name}.png'
            fig.savefig(path, bbox_inches=None)
            self.names.add(name)
            display(Image(data=path.read_bytes()), metadata={'filename': path.name, OUTPUT_KEY: payload})
            plt.close(fig)
            return
        title_artist = fig._suptitle or next(
            (axis.title for axis in fig.axes if axis.get_title()), None)
        if title_artist is None:
            raise ValueError(f'Figure {name!r} has no title to number')
        title = re.sub(r'^Figure\s+\d+\.\s*', '', title_artist.get_text())
        image_name = f'{name}.png'
        self.unnumbered_dir.mkdir(parents=True, exist_ok=True)
        title_artist.set_text(title)
        fig.savefig(self.unnumbered_dir / image_name, bbox_inches='tight')
        # Rendering a name again (rerunning its cell) replaces the figure and keeps its number. Two cells that
        # render one name in a full run are caught where it matters: the report refuses two outputs of a name.
        if name not in self.numbers:
            self.number += 1
            self.numbers[name] = self.number
        self.names.add(name)
        title_artist.set_text(f'Figure {self.numbers[name]}. {title}')
        fig.savefig(self.export_dir / image_name, bbox_inches='tight')
        display(fig, metadata={'filename': image_name, OUTPUT_KEY: payload})
        plt.close(fig)

    def save_unnumbered(self, fig, name, *, bbox_inches='tight'):
        """Save a reusable figure asset without adding it to the reader's report flow."""
        safe_name(name)
        self.unnumbered_dir.mkdir(parents=True, exist_ok=True)
        path = self.unnumbered_dir / f'{name}.png'
        fig.savefig(path, bbox_inches=bbox_inches)
        self.names.add(name)
        plt.close(fig)
        return path

    def export_unnumbered(self, name, destination):
        """Copy an existing unnumbered figure to another publication tree."""
        safe_name(name)
        source = self.unnumbered_dir / f'{name}.png'
        if not source.is_file():
            raise FileNotFoundError(f'Figure has not been rendered: {source}')
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return destination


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
