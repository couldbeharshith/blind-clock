"""Derive shared, simultaneous evaluation scenes from the FHWA downloads used by prepare_sites."""

from collections import defaultdict
import csv
import gzip
from math import hypot
from pathlib import Path
from statistics import median
from prepare_sites import starts

# Site origin in US survey data coordinates (feet), road direction rounded from endpoints.
AXES = {
    'i-80': (6042761, 2133899, -0.14, 1),
    'us-101': (6451806, 1872699, 1, -0.89),
    'lankershim': (6452139, 1873300, 0.34, 1),
}


def windows(site):
    with gzip.open('tests/' + site + '.csv.gz', 'rt') as f:
        excluded = {int(r[0]) for r in csv.reader(f)}
    groups = defaultdict(list)
    with open('build/' + site + '.download.csv', newline='') as f:
        reader = csv.reader(f)
        next(reader)
        for key, frame, t, x, y in reader:
            if int(key) in excluded:
                continue
            ms = int(t) - starts[site]
            groups[ms // 5000, int(key)].append((ms % 5000, float(x), float(y)))
    ox, oy, u, v = AXES[site]
    assert [round(median(p[j] for a in groups.values() for p in a)) for j in (1, 2)] == [ox, oy]
    scale = 0.3048 / hypot(u, v)
    for (block, key), rows in sorted(groups.items()):
        rows.sort()
        if [r[0] for r in rows] != list(range(0, 5000, 100)):
            continue
        if any(hypot(x - a, y - b) >= 12 for (_, x, y), (_, a, b) in zip(rows, rows[1:])):
            continue
        points = [
            (10 + scale * (v * (x - ox) - u * (y - oy)), scale * (u * (x - ox) + v * (y - oy)))
            for _, x, y in rows
        ]
        if any(abs(x - 10) <= 100 and abs(y) <= 100 for x, y in points):
            yield block, key, points


if __name__ == '__main__':
    for site in AXES:
        lines = [
            f'{block},{key},' + ','.join(f'{x:.6f},{y:.6f}' for x, y in pts) + '\n'
            for block, key, pts in windows(site)
        ]
        print(site, len(lines))
        Path('tests', site + '-gate.csv.gz').write_bytes(
            gzip.compress(''.join(lines).encode(), mtime=0)
        )
