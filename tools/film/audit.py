"""Pair vehicles, never individual frames. Cutoff selection cannot see test outcomes."""

from collections import defaultdict
import csv
import random
import statistics


def analyze(source):
    rows = defaultdict(dict)
    with source.open() as f:
        for line in csv.reader(f):
            if line[0] == 'bound':
                continue
            bound, vehicle, cut, n, issued, miss, escapes = map(int, line)
            assert n == 4035 and 0 <= miss <= issued <= n and 0 <= escapes <= issued
            assert vehicle not in rows[bound, cut]
            rows[bound, cut][vehicle] = (n, issued, miss, escapes)
    vehicles = sorted(rows[-1, -1])
    assert len(vehicles) == 400 and len(rows) == 84
    train, test = vehicles[::2], vehicles[1::2]
    result = {}
    for bound in [-1, 400]:
        cuts = list(range(0, 2001, 50))

        def group(cut, ids):
            data = rows[bound, cut]
            assert sorted(data) == vehicles
            return [sum(x) for x in zip(*(data[id] for id in ids))]

        target = group(-1, train)[1]
        best = min(cuts, key=lambda c: abs(group(c, train)[1] - target))
        series = {c: group(c, test) for c in [-1] + cuts}
        # Paired percentile interval, conditional on the selected cutoff.
        rng = random.Random(7441)
        diffs = []
        for _ in range(2000):
            sample = rng.choices(test, k=len(test))
            _, sa, ma, _ = group(best, sample)
            _, sb, mb, _ = group(-1, sample)
            diffs.append(100 * (ma / sa - mb / sb))
        ci = statistics.quantiles(diffs, n=40, method='inclusive')
        summary = dict(
            cutoff=best,
            curve=series,
            interval=[round(ci[i], 3) for i in (0, -1)],
            train=dict(bc=target, fixed=group(best, train)[1]),
        )
        result[bound] = summary
        print(
            'Bound',
            bound,
            'cut',
            best,
            'fixed',
            series[best],
            'dynamic',
            series[-1],
            summary['interval'],
        )
    return result
