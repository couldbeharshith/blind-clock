"""Validate a full run and refresh the film inputs and portable evidence."""

from pathlib import Path
from audit import analyze
import csv, gzip, hashlib, itertools, json, shutil

root = Path(__file__).resolve().parents[2]
out = root / 'build/results'
dest = root / 'submission/evidence'
for line in (out / 'sha256.txt').read_text().splitlines():
    digest, name = line.split()
    assert hashlib.sha256((root / 'build' / name).read_bytes()).hexdigest() == digest
for trial, counts in json.loads((out / 'running.json').read_text()).items():
    with gzip.open(out / (trial + '.csv.gz'), 'rt') as f:
        rows = list(csv.DictReader(f))
    for role, priorities in counts.items():
        for priority, n in priorities.items():
            assert n == sum(
                r['role'] == role and r['event'] == 'THRUNNING' and r['priority'] == priority
                for r in rows
            )
    assert counts['worker']['10'] > 0
    assert counts['daemon']['11' if trial == 'priority' else '10'] > 0
live = [json.loads(line) for line in (out / 'live.jsonl').read_text().splitlines()]
assert live[-1]['expires'] >= 3 and live[-1]['failures'] == 0
assert len({r['daemon'] for r in live}) == 1
assert all(a['time'] <= b['time'] and a['wakes'] < b['wakes'] for a, b in zip(live, live[1:]))
with (out / 'fleet.csv').open() as f:
    rows = list(csv.DictReader(f))
methods = ['hold', 'velocity', 'acceleration', 'exact_clock', 'blindclock']
assert [(int(r['delay']), int(r['skew']), int(r['outage']), r['method']) for r in rows] == list(
    itertools.product([100, 400, 800], [-400, -100, 0, 100, 400], [0, 800, 1600], methods)
)
for r in rows:
    assert int(r['n']) == 400 * (94 - int(r['delay']) // 100)
    assert int(r['baseline_miss']) <= int(r['paired']) <= int(r['issued']) <= int(r['n'])
    assert int(r['bc_miss']) <= int(r['paired'])
totals = {
    m: {
        key: sum(int(r[key]) for r in rows if r['method'] == m)
        for key in (
            'n',
            'issued',
            'miss',
            'paired',
            'baseline_miss',
            'bc_miss',
            'outside',
            'live_outside',
        )
    }
    for m in methods
}
print(totals['velocity'], totals['blindclock'])
# Distance each vehicle moved in the first 9.9 seconds, in metres.
with (root / 'tests/fleet.csv').open() as f:
    paths = [list(g) for _, g in itertools.groupby(csv.reader(f), key=lambda r: r[0])]
assert len(paths) == 400 and all(len(p) == 100 for p in paths)
import math

distance = [
    round(math.dist(list(map(float, p[0][2:])), list(map(float, p[-1][2:]))) * 0.3048, 2)
    for p in paths
]
for name in [
    'run1.log',
    'run2.log',
    'run3.log',
    'sha256.txt',
    'schedule.log',
    'running.json',
    'normal.csv.gz',
    'priority.csv.gz',
    'live.jsonl',
    'fleet.csv',
    'expired.png',
]:
    if name.endswith('.log'):
        lines = (out / name).read_text().splitlines()
        (dest / name).write_text(''.join(line.rstrip() + '\n' for line in lines), newline='\n')
    else:
        shutil.copyfile(out / name, dest / name)
shutil.copyfile(out / 'trace1.jsonl', dest / 'demo.jsonl')
audit = analyze(out / 'audit.csv')
with (dest / 'audit.csv.gz').open('wb') as f:
    f.write(gzip.compress((out / 'audit.csv').read_bytes(), mtime=0))
(dest / 'audit.json').write_text(json.dumps(audit, indent=2), newline='\n')
import sys

sys.path.insert(0, str(root / 'tools'))
from sites import SITES, summarize

sites = {}
allrows = [dict(site='peachtree', **row) for row in rows]
distances = {'peachtree': distance}
for site in SITES:
    with gzip.open(out / site / 'scores.csv.gz', 'rt') as f:
        allrows.extend(dict(site=site, **row) for row in csv.DictReader(f))
    with gzip.open(root / 'tests' / (site + '.csv.gz'), 'rt') as f:
        paths = [list(g) for _, g in itertools.groupby(csv.reader(f), key=lambda r: r[0])]
    assert len(paths) == 400 and all(len(p) == 100 for p in paths)
    distances[site] = [
        round(math.dist(list(map(float, p[0][2:])), list(map(float, p[-1][2:]))) * 0.3048, 2)
        for p in paths
    ]
    assert (
        gzip.decompress((root / 'tests' / (site + '.csv.gz')).read_bytes())
        == (out / site / 'fleet.csv').read_bytes()
    )
    folder = dest / site
    folder.mkdir(exist_ok=True)
    sites[site] = summarize(out / site, audit)
    for name in ['audit.csv.gz', 'scores.csv.gz']:
        shutil.copyfile(out / site / name, folder / name)
(dest / 'sites.json').write_text(json.dumps(sites, indent=2), newline='\n')
combined = {
    m: {key: sum(int(r[key]) for r in allrows if r['method'] == m) for key in totals[m]}
    for m in methods
}
assert combined['acceleration']['paired'] == combined['velocity']['paired']
(dest / 'combined.json').write_text(json.dumps(combined, indent=2), newline='\n')
data = dict(
    sites=sites,
    audit=audit,
    scores=combined,
    distances=distances,
    rows=[
        {
            key: (value if key in ('method', 'site') else int(value))
            for key, value in row.items()
            if key != 'sum_m'
        }
        for row in allrows
    ],
)
(root / 'tools/film/study.js').write_text(
    'window.study=' + json.dumps(data, separators=(',', ':')) + ';\n', newline='\n'
)
