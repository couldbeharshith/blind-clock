"""Exploratory point-only counterfactual for the shared-gate study."""

import csv
import gzip
import json
import gate


def contact(points, t):
    j = min(t, 12) - 1
    lo, hi = 0.0, 2.0
    for axis, (lower, upper) in enumerate(((0.0, 20.0), (-1.75, 1.75))):
        v = (points[j][axis] - points[j - 3][axis]) / 0.3
        pos = points[j][axis] + v * ((t - j) * 0.1)
        if not v:
            if not lower <= pos <= upper:
                return -1
            continue
        a, b = sorted(((lower - pos) / v, (upper - pos) / v))
        lo, hi = max(lo, a), min(hi, b)
        if lo > hi:
            return -1
    return min(1950, int(lo * 20) * 50)


def analyze(folder):
    results = {}
    threshold = None
    for site in gate.SITES:
        data = gate.load(folder, site)
        # gate.load preserves the order of the input trajectories.
        with gzip.open(gate.ROOT / 'tests' / (site + '-gate.csv.gz'), 'rt') as f:
            for row, (_, _, predictions) in zip(csv.reader(f), data, strict=True):
                points = list(zip(map(float, row[2::2]), map(float, row[3::2])))
                for t, entry in enumerate(predictions, 10):
                    value = contact(points, t)
                    if t < 20:
                        assert value == entry[2]
                    entry.append(value)
        if threshold is None:
            curve = [gate.score(data, 3, h) for h in range(0, 2001, 50)]
            threshold = max(r['horizon'] for r in curve if 20 * r['false'] <= r['negative'])
        results[site] = gate.score(data, 3, threshold)
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(analyze(gate.ROOT / 'submission/evidence/gate'), indent=2))
