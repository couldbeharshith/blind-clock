"""Independent position labels, cross-study checks and deliberately broken captures."""

import contextlib
import csv
import gzip
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import studies

CAPTURE = ROOT / 'submission/evidence/studies'


class StudyTests(unittest.TestCase):
    def test_labels(self):
        with (ROOT / 'tests/fleet.csv').open() as f:
            records = list(csv.reader(f))
        self.assertEqual(len(records), 40000)
        events = negative = ranked = 0
        for start in range(0, len(records), 400):
            occupied = []
            for k, (x, y) in enumerate([(5, -25), (10, -35), (15, -45), (23, -25)]):
                pos = start + 100 * k
                _, _, a, b = records[pos]
                times = {
                    i
                    for i, (_, _, u, v) in enumerate(records[pos : pos + 100])
                    if 0 <= x + 0.3048 * (float(u) - float(a)) <= 20
                    and abs(y + 0.3048 * (float(v) - float(b))) <= 1.75
                }
                events += 26 <= min(times, default=100) < 80
                occupied.append(times)
            for t in range(6, 80):
                window = set(range(t, t + 21))
                absent = sum(window.isdisjoint(group) for group in occupied)
                negative += absent
                ranked += absent < 4
        for row in studies.rows(CAPTURE / 'crossings.csv'):
            self.assertEqual(
                [events, negative, ranked],
                [int(row[k]) for k in ('events', 'negative_ticks', 'ranked')],
            )

    def test_policy_against_prior_capture(self):
        for site in ('policy', *studies.SITES):
            folder = CAPTURE.parent if site == 'policy' else CAPTURE.parent / site
            with gzip.open(folder / 'audit.csv.gz', 'rt') as f:
                data = [r for r in csv.DictReader(f) if r['bound'] == '400']
            for row, cut in zip(studies.rows(CAPTURE / (site + '.csv'))[::2], ('200', '-1')):
                selected = sorted(
                    (r for r in data if r['cutoff_ms'] == cut), key=lambda r: int(r['vehicle'])
                )
                self.assertEqual(len(selected), 400)
                for old, new in [
                    ('issued', 'test_issued'),
                    ('miss', 'errors'),
                    ('escapes', 'escapes'),
                ]:
                    self.assertEqual(sum(int(r[old]) for r in selected[1::2]), int(row[new]))

    def test_budgets_and_corruption(self):
        with contextlib.redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as tmp:
            studies.check(CAPTURE / 'repeat', 50)
            with self.assertRaises(SystemExit):
                studies.check(CAPTURE, 20)
            folder = Path(tmp)
            for p in CAPTURE.iterdir():
                if p.is_file():
                    shutil.copyfile(p, folder / p.name)
            for name in (
                'idle.csv',
                'busy.csv',
                'raised.csv',
                'crossings.csv',
                'policy.csv',
                'sha256.txt',
            ):
                path = folder / name
                original = path.read_text()
                path.write_text(original[: original.rstrip().rfind('\n')])
                with self.assertRaises((AssertionError, ValueError), msg=name):
                    studies.check(folder, 50)
                path.write_text(original)


if __name__ == '__main__':
    unittest.main()
