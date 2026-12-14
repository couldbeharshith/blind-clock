"""Local decision for a trusted adapter CSV. Uses the same C engine as blindclockd."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import witness

ROOT = Path(__file__).resolve().parents[1]


def run(path, minimum, max_gap, tail, details=False):
    if not 0 <= tail <= 60000 or not 0 <= minimum <= 2000 or max_gap <= 0:
        raise ValueError('Require 0..60000 ms tail, 0..2000 ms minimum and positive gap')
    raw = path.read_bytes()
    if b'\0' in raw or any(len(line) > 509 for line in raw.splitlines()):
        raise ValueError('Invalid CSV line')
    data = raw.decode('ascii').replace('\r\n', '\n')
    if '\r' in data:
        raise ValueError('Expected LF or CRLF')
    if not shutil.which('gcc'):
        raise ValueError('Install a C11 host GCC on PATH for custom replay')
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / 'replay.exe'
        subprocess.run(
            [
                'gcc',
                '-std=c11',
                '-O2',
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
        result = subprocess.run([exe], input=data, text=True, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.strip() or 'Empty input')
        decisions = list(csv.DictReader(io.StringIO(result.stdout)))
    rows = list(csv.DictReader(io.StringIO(data)))
    if not rows or len(rows) != len(decisions):
        raise ValueError('Expected one engine decision per input')
    issues = []
    gaps = []
    tails = []
    first_slot = {}
    first_object = {}
    prior = {}
    expected = {}

    def flag(key, seq, reason, due, at, **detail):
        issues.append(
            dict(
                object=key[0],
                source=key[1],
                sequence=seq,
                reason=reason,
                deadline_ms=due,
                observed_ms=at,
                **detail
            )
        )

    def close(key, at, final=False):
        then, seq, left = prior[key]
        (tails if final else gaps).append(at - then)
        if at - then > max_gap:
            flag(key, seq, 'arrival_gap', then + max_gap, at, gap_ms=at - then)
        if left and (at - then > left or (final and at - then == left)):
            flag(key, seq, 'precision_expired', then + left, at, uncovered_ms=at - then - left)

    for row, decision in zip(rows, decisions):
        d = {key: int(value) for key, value in decision.items()}
        key = d['id'], d['source']
        t = d['at']
        first_object.setdefault(key[0], t)
        first_slot.setdefault(key, t - first_object[key[0]])
        if first_slot[key] > max_gap and key not in prior:
            flag(key, d['seq'], 'late_first_source', first_object[key[0]] + max_gap, t)
        expected[key[0]] = int(float(row['expected']))
        if key in prior:
            close(key, t)
        if d['remaining'] < minimum or not d['usable'] & (1 << key[1]):
            flag(
                key,
                d['seq'],
                'insufficient_lifetime',
                t + d['remaining'],
                t,
                remaining_ms=d['remaining'],
                midpoint_gain_ms=d['gain'],
                residual_ms=max(0, minimum - d['remaining'] - d['gain']),
                action=(
                    'inspect age, confidence and motion bounds'
                    if not d['gain']
                    else (
                        'clock correction alone is insufficient'
                        if d['remaining'] + d['gain'] < minimum
                        else 'investigate clock bound'
                    )
                ),
            )
        if key in prior and d['seq'] != prior[key][1] + 1:
            flag(key, d['seq'], 'sequence_gap', t, t, previous=prior[key][1])
        prior[key] = (t, d['seq'], d['remaining'])
    end = t + tail
    for key in prior:
        close(key, end, True)
    for obj, mask in expected.items():
        for source in range(4):
            if mask & (1 << source) and (obj, source) not in prior:
                flag((obj, source), None, 'never_observed', None, end)
    issues.sort(key=lambda r: r['observed_ms'])
    verdict = dict(
        passed=not issues,
        scope='per-source model time',
        sha256=hashlib.sha256(raw).hexdigest(),
        reports=len(rows),
        streams=len(prior),
        until_ms=end,
        min_ms=minimum,
        max_gap_ms=max_gap,
        native_read_lag_ms=None,
        first=issues[0] if issues else None,
        violations=issues,
    )

    verdict['checks'] = {
        'scheduled_gap': dict(
            status='unchecked' if not gaps else 'fail' if max(gaps) > max_gap else 'pass',
            maximum_ms=max(gaps, default=None),
            pairs=len(gaps),
        ),
        'final_silence': dict(
            maximum_ms=max(tails),
            extra_tail_ms=tail,
            status='fail' if max(tails) > max_gap else 'pass',
        ),
        'first_source_delay': dict(
            maximum_ms=max(first_slot.values()),
            status=(
                'fail'
                if any(r['reason'] in ('never_observed', 'late_first_source') for r in issues)
                else 'pass'
            ),
        ),
        'model_precision': dict(
            status=(
                'fail'
                if any(
                    r['reason'] in ('precision_expired', 'insufficient_lifetime')
                    for r in issues
                )
                else 'pass'
            ),
            minimum_ms=min(int(d['remaining']) for d in decisions),
        ),
        'dispatch_gap': dict(status='unchecked'),
        'native_precision': dict(status='unchecked'),
        'subscriber': dict(status='unchecked'),
    }
    if details:
        verdict['model_rows'] = decisions
    return verdict


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('csv', type=Path)
    parser.add_argument('--min-ms', type=int, required=True)
    parser.add_argument('--max-gap-ms', type=int, required=True)
    parser.add_argument('--tail-ms', type=int, default=0)
    parser.add_argument('--guest')
    parser.add_argument(
        '--folder', type=Path, help='capture to a new folder or audit a saved native trace'
    )
    parser.add_argument('--subscriber-ms', type=int)
    args = parser.parse_args()
    if args.subscriber_ms is not None and args.subscriber_ms < 0:
        parser.error('Subscriber limit must be nonnegative')
    if args.guest and not args.folder or bool(args.folder) != (args.subscriber_ms is not None):
        parser.error('Native checks need --folder and --subscriber-ms')
    try:
        verdict = run(args.csv, args.min_ms, args.max_gap_ms, args.tail_ms, bool(args.folder))
        if args.folder:
            folder = args.folder.resolve()
            if args.guest:
                witness.collect(args.guest, folder, args.csv, verdict)
            if args.csv.read_bytes().replace(b'\r\n', b'\n') != (
                folder / 'input.csv'
            ).read_bytes().replace(b'\r\n', b'\n'):
                raise ValueError('Wrong trace for this CSV')
            verdict = witness.join(verdict, folder, args.subscriber_ms)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(json.dumps(verdict, indent=2))
    raise SystemExit(0 if verdict['passed'] else 1)
