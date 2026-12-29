#!/usr/bin/env python3
"""Fetch a city's boundary and main roads from OpenStreetMap for the camera map (ODbL; credit OpenStreetMap).

    camera_map_data.py CITY SOUTH WEST NORTH EAST OUTPUT.json
"""
import json
import sys
import urllib.parse
import urllib.request

OVERPASS = 'https://overpass-api.de/api/interpreter'
CLASSES = 'motorway|motorway_link|trunk|primary|secondary|tertiary'


def rings(members):
    """Join the outer ways of a boundary relation end to end into closed rings."""
    parts = [[[p['lon'], p['lat']] for p in m['geometry']]
             for m in members if m['type'] == 'way' and m.get('role') == 'outer']
    joined = []
    while parts:
        ring = parts.pop()
        while ring[0] != ring[-1]:
            for index, part in enumerate(parts):
                if ring[-1] in (part[0], part[-1]):
                    parts.pop(index)
                    ring += (part if part[0] == ring[-1] else part[::-1])[1:]
                    break
            else:
                raise ValueError('The city boundary does not close')
        joined.append(ring)
    return joined


def main(city, south, west, north, east, output):
    box = f'{south},{west},{north},{east}'
    query = (f'[out:json][timeout:60];(way["highway"~"^({CLASSES})$"]({box});'
             f'relation["boundary"="administrative"]["name"="{city}"]({box}););out geom;')
    request = urllib.request.Request(OVERPASS, urllib.parse.urlencode({'data': query}).encode(),
                                     {'User-Agent': 'camera-map/1.0'})
    with urllib.request.urlopen(request, timeout=90) as response:
        elements = json.load(response)['elements']
    boundary = [ring for e in elements if e['type'] == 'relation' for ring in rings(e['members'])]
    roads = [{'class': e['tags']['highway'], 'points': [[p['lon'], p['lat']] for p in e['geometry']]}
             for e in elements if e['type'] == 'way']
    with open(output, 'w', encoding='utf-8') as handle:
        json.dump({'boundary': boundary, 'roads': roads}, handle, separators=(',', ':'))
    print(f'{output}: {len(boundary)} boundary ring(s), {len(roads)} roads')


if __name__ == '__main__':
    if len(sys.argv) != 7:
        sys.exit(__doc__)
    main(*sys.argv[1:])
