import json

import matplotlib.pyplot as plt
import pytest

from flock.camera_map import draw_camera_map, load_base_map

BASE = {
    'boundary': [[[0, 0], [1, 0], [1, 1], [0, 0]]],
    'roads': [{'class': 'primary', 'points': [[0, 0], [1, 1]]}],
}


def draw(sites):
    return draw_camera_map(BASE, sites, title='Cameras', place_name='TOWN', place_point=(.5, .5),
                           road_labels=[('Main St', .5, .5, 0)], footnote='Source')


def test_legend_counts_the_cameras_at_each_site():
    fig = draw([('Main St', [(.2, .2), (.3, .3)]), ('Side St', [(.6, .6)])])
    texts = [text.get_text() for text in fig.texts]
    plt.close(fig)
    assert 'Main St\n2 cameras' in texts
    assert 'Side St\n1 camera' in texts


@pytest.mark.parametrize('sites', [[], [('Main St', [])]])
def test_a_map_without_cameras_is_refused(sites):
    with pytest.raises(ValueError):
        draw(sites)


def test_base_map_needs_a_boundary_and_roads(tmp_path):
    path = tmp_path / 'map.json'
    path.write_text(json.dumps({'boundary': [], 'roads': []}))
    with pytest.raises(ValueError):
        load_base_map(path)
