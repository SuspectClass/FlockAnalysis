"""Draw a map of camera locations over a city's boundary and main roads."""
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

_INK, _MARK, _MUTED, _LAND, _OUTSIDE = '#14213d', '#d62828', '#6b7280', '#d6deeb', '#f7f8f9'
# Line width and color by OpenStreetMap highway class, drawn in this order (freeways last, on top).
_ROADS = {
    'tertiary': (1.0, '#bcc3cf'), 'secondary': (1.4, '#b0b8c6'), 'primary': (1.8, '#aab3c2'),
    'motorway_link': (1.0, '#b8c0cc'), 'trunk': (3.0, '#8d99ae'), 'motorway': (3.0, '#8d99ae'),
}


def load_base_map(path):
    """Read `{"boundary": [ring, ...], "roads": [{"class": str, "points": [[lon, lat], ...]}]}`."""
    base = json.loads(Path(path).read_text(encoding='utf-8'))
    if not base.get('boundary') or not base.get('roads'):
        raise ValueError(f'The base map needs a boundary and roads: {path}')
    return base


def draw_camera_map(base, sites, *, title, place_name, place_point, road_labels, footnote):
    """Return a figure with one numbered marker for each site.

    `sites` lists `(name, points)` in marker order, where `points` holds the `(lon, lat)` of each camera there.
    `road_labels` lists `(text, lon, lat, rotation)`; `place_point` is the `(lon, lat)` of the place name.
    """
    if not sites or any(not points for _, points in sites):
        raise ValueError('Every camera site needs at least one camera')
    # Wide and short, so that it fits on a page beside its text: the map on the left, the legend on its right.
    fig = plt.figure(figsize=(8, 5))
    ax = fig.add_axes((0.01, 0.06, 0.64, 0.85))
    ax.set_facecolor(_OUTSIDE)
    for ring in base['boundary']:
        lons, lats = zip(*ring)
        ax.fill(lons, lats, color=_LAND, zorder=0)
        ax.plot(lons, lats, color='#9aa3b2', lw=1, ls=(0, (5, 3)), zorder=1)
    for order, (road_class, (width, color)) in enumerate(_ROADS.items()):
        lines = [road['points'] for road in base['roads'] if road['class'] == road_class]
        ax.add_collection(LineCollection(lines, colors=color, linewidths=width, zorder=2 + order / 10))
    for text, lon, lat, rotation in road_labels:
        ax.text(lon, lat, text, fontsize=8, color='#4b5563', rotation=rotation, ha='center', va='center', zorder=4,
                bbox={'boxstyle': 'round,pad=0.15', 'fc': 'white', 'ec': 'none', 'alpha': .85})
    ax.text(place_point[0], place_point[1], place_name, fontsize=22, fontweight='bold', color=_INK, alpha=.55, ha='center',
            va='center', zorder=4)
    for number, (name, points) in enumerate(sites, start=1):
        lon, lat = (sum(values) / len(points) for values in zip(*points))
        ax.plot(lon, lat, 'o', ms=20, color=_MARK, mec='white', mew=2, zorder=6)
        ax.text(lon, lat, str(number), color='white', fontsize=11, fontweight='bold', ha='center', va='center',
                zorder=7)
        x, y = .685, .84 - .12 * (number - 1)
        fig.text(x, y, str(number), color='white', fontsize=10, fontweight='bold', ha='center', va='center',
                 bbox={'boxstyle': 'circle,pad=0.3', 'fc': _MARK, 'ec': _MARK})
        fig.text(x + .028, y, f'{name}\n{len(points)} camera{"" if len(points) == 1 else "s"}', fontsize=10,
                 color=_INK, va='center', linespacing=1.4)
    fig.text(.01, .015, footnote, fontsize=8, color=_MUTED)
    lons, lats = zip(*(point for ring in base['boundary'] for point in ring))
    pad = .008
    ax.set_xlim(min(lons) - pad, max(lons) + pad)
    ax.set_ylim(min(lats) - pad, max(lats) + pad)
    # One degree of longitude is shorter than one of latitude; 'datalim' widens the view to fill the box.
    ax.set_aspect(1 / math.cos(math.radians(sum(lats) / len(lats))), adjustable='datalim')
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.suptitle(title, fontsize=17, fontweight='bold', color=_INK)
    return fig
