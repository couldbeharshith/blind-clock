"""Negative evidence checks for v2 loss captures and the trusted CSV adapter."""

import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import loss
import diagnose
import witness
import link
import json

BASE = ROOT / 'submission/evidence/loss'


class LossTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'requires host GCC')
    def test_native_witness(self):
        for name, ok in [
            ('original', False),
            ('clock-only', False),
            ('cadence-only', False),
            ('repaired', True),
        ]:
            folder = BASE.parent / 'trace' / name
            model = diagnose.run(folder / 'input.csv', 100, 600, 0, True)
            result = witness.join(model.copy(), folder, 50)
            self.assertEqual(result['passed'], ok)
            saved = json.loads((folder / 'verdict.json').read_text())
            self.assertEqual(result['timeline'], saved['timeline'])
            self.assertEqual(result['violations'], saved['violations'])
            self.assertEqual(result['checks'], saved['checks'])
        self.assertFalse(witness.join(model.copy(), folder, 1)['passed'])
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'capture'
            shutil.copytree(folder, copy)
            puts = copy / 'puts.csv'
            original = puts.read_text()
            # Delay one intermediate update while preserving its identity.
            puts.write_text(original.replace('600,600,', '600,750,'))
            (copy / 'capture.json').unlink()
            witness.seal(copy)
            late = witness.join(model.copy(), copy, 50)
            self.assertEqual(late['checks']['dispatch_gap']['status'], 'fail')
            self.assertEqual(late['checks']['subscriber']['status'], 'pass')
            self.assertFalse(late['passed'])
            puts.write_text(original)
            raw = copy / 'input.csv'
            data = raw.read_text()
            raw.write_text(data.replace('0.25', '0.50'))
            (copy / 'capture.json').unlink()
            witness.seal(copy)
            with self.assertRaisesRegex(ValueError, 'disk disagrees'):
                witness.join(model.copy(), copy, 50)
            raw.write_text(data)
            events = copy / 'events.csv'
            text = events.read_text()
            events.write_text(text.splitlines()[0] + '\n')
            with self.assertRaises(ValueError):
                witness.join(model.copy(), copy, 50)
            (copy / 'capture.json').unlink()
            witness.seal(copy)
            missing = witness.join(model.copy(), copy, 50)
            self.assertFalse(missing['passed'])
            self.assertTrue(any(t['status'] == 'inconclusive' for t in missing['timeline']))
            lines = text.splitlines()
            first = lines[1].split(',')
            first[3] = str(int(first[3]) + 1)
            lines[1] = ','.join(first)
            events.write_text('\n'.join(lines) + '\n')
            with self.assertRaises(ValueError):
                witness.join(model.copy(), copy, 50)

    @unittest.skipUnless(shutil.which('gcc'), 'requires host GCC')
    def test_sparse_feed(self):
        lines = (ROOT / 'examples/adapter.csv').read_text().splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.csv'
            path.write_text('\n'.join(lines[:2]) + '\n')
            single = diagnose.run(path, 800, 600, 0)
            self.assertEqual(
                single['checks']['scheduled_gap'],
                dict(status='unchecked', maximum_ms=None, pairs=0),
            )
            self.assertEqual(single['first']['residual_ms'], 50)
            path.write_text(
                lines[0]
                + '\n'
                + lines[1].replace(',3,8,', ',3,12,')
                + '\n'
                + '700,17,2,12,1,0,0,9,4,0,0,0,0,0,1\n'
            )
            late = diagnose.run(path, 100, 600, 0)
            self.assertEqual(late['checks']['first_source_delay']['maximum_ms'], 700)
            self.assertTrue(any(r['reason'] == 'late_first_source' for r in late['violations']))

    def test_window_edges(self):
        rows = [dict(reaped=20, done=45), dict(reaped=50, done=70)]
        self.assertEqual(loss.within_exit(rows, [10, 20, 32, 45, 50, 70, 90]), [12, 13, 20])

    def test_link(self):
        folder = BASE.parent / 'link'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(link.check(folder), {1: True, 4: False})
        data = json.loads((folder / 'run2.json').read_text())
        data['batches'][0]['after'][1] += 20
        self.assertFalse(link.audit(data, 1)['passed'])
        data = json.loads((folder / 'run2.json').read_text())
        data['batches'][0]['replies'][0][4] += 1
        with self.assertRaises(AssertionError):
            link.audit(data, 1)

    def test_invariants(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            directory = Path(tmp)
            for f in BASE.iterdir():
                if f.is_file():
                    shutil.copyfile(f, directory / f.name)
            loss.check(directory, 50, 40)
            loss.check(BASE / 'repeat', 50, 40)
            loss.check(BASE / 'paired', 50, 40, True)
            with self.assertRaisesRegex(SystemExit, 'p10/32$'):
                loss.check(BASE / 'paired', 50, 20, True)
            path = directory / (loss.LABELS[0] + '-peer.csv')
            original = path.read_text()
            peer = loss.integers(path)
            for step in (1, 6):
                path.write_text(
                    'seq,completed\n'
                    + ''.join(
                        f"{i+1},{peer[0]['completed']+step*i}\n" for i in range(len(peer))
                    )
                )
                # Even a fresh checksum cannot rescue an impossible timeline.
                loss.seal(directory, loss.LABELS)
                with self.assertRaises(AssertionError):
                    loss.check(directory, 50, 40)
            path.write_text(original)
            loss.seal(directory, loss.LABELS)
            index = directory / 'run.json'
            saved = index.read_text()
            index.unlink()
            with self.assertRaises(FileNotFoundError):
                loss.check(directory, 50, 40)
            index.write_text(saved)
            for name in ('sha256.txt', 'queue.csv', loss.LABELS[0] + '.csv'):
                path = directory / name
                original = path.read_text()
                path.write_text('\n'.join(original.splitlines()[:-1]) + '\n')
                with self.assertRaises(AssertionError):
                    loss.check(directory, 50, 40)
                path.write_text(original)
            src, dst = [directory / (name + '.csv') for name in loss.LABELS[:2]]
            one, two = src.read_text(), dst.read_text()
            src.write_text(two)
            dst.write_text(one)
            with self.assertRaises(AssertionError):
                loss.check(directory, 50, 40)
            src.write_text(one)
            dst.write_text(two)
            with self.assertRaises(SystemExit):
                loss.check(directory, 50, 20, report=directory / 'result.json')
            verdict = json.loads((directory / 'result.json').read_text())
            self.assertFalse(verdict['passed'])
            self.assertEqual(len(verdict['violations']), 117)
            with self.assertRaises(SystemExit):
                loss.check(directory, 1, 40)
            for suffix, field, bad in [
                ('', 0, '5'),
                ('', 1, '0'),
                ('', 2, '31'),
                ('', 4, '0'),
                ('', 8, '0'),
                ('', 9, '0'),
                ('', 10, '8193'),
                ('', 11, '0'),
                ('', 12, '2'),
                ('', 13, '1'),
                ('-peer', 0, '7'),
                ('-peer', 1, '999999999'),
            ]:
                path = directory / (loss.LABELS[0] + suffix + '.csv')
                original = path.read_text()
                lines = original.splitlines()
                row = lines[1].split(',')
                row[field] = bad
                lines[1] = ','.join(row)
                path.write_text('\n'.join(lines))
                with self.assertRaises(AssertionError, msg=(suffix, field)):
                    loss.check(directory, 50, 40)
                path.write_text(original)

    @unittest.skipUnless(shutil.which('gcc'), 'requires a host C11 compiler')
    def test_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'adapter.exe'
            subprocess.run(
                [
                    'gcc',
                    '-std=c11',
                    '-Wall',
                    '-Wextra',
                    '-Werror',
                    '-Iinclude',
                    'examples/adapter.c',
                    'src/engine.c',
                    '-lm',
                    '-o',
                    exe,
                ],
                cwd=ROOT,
                check=True,
            )

            def replay(text):
                return subprocess.run([exe], input=text, text=True, capture_output=True)

            fixture = (ROOT / 'examples/adapter.csv').read_text()
            result = replay(fixture)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, (BASE / 'adapter-out.csv').read_text())
            detail = subprocess.run(
                [exe, '17', '800'], input=fixture, text=True, capture_output=True, check=True
            )
            self.assertEqual(detail.stdout, (BASE.parent / 'fanout/tail.csv').read_text())
            lost, back, tail = detail.stdout.splitlines()[-3:]
            self.assertEqual(tail.split(',')[4:9], ['3', '0', '0', '0', '18'])
            self.assertEqual(
                subprocess.run(
                    [exe, '42'], input=fixture, text=True, capture_output=True
                ).returncode,
                2,
            )
            self.assertEqual(lost.split(',')[4:9], ['2', '0', '0', '0', '18'])
            self.assertEqual(back.split(',')[4:9], ['3', '750', '0', '8', '0'])
            for bad in ['-1', 'NaN', 'inf', '1.5', '4294967296', '', '3x']:
                self.assertEqual(
                    replay(fixture.replace(',17,', ',' + bad + ',', 1)).returncode, 2
                )
            self.assertEqual(replay(fixture.replace('1100,', '999,')).returncode, 2)
            self.assertEqual(replay(fixture.replace('17,3,8,2', '17,3,8,1')).returncode, 2)


if __name__ == '__main__':
    unittest.main()
