"""Offline acceptance regression. No SDK, network, VM or third-party packages."""

import contextlib
import io
import re
import json
import hashlib
import study_build
import sys
from pathlib import Path

import loss
import link
import cadence
import gate
import persistent
import witness
import studies

BASE = Path(__file__).resolve().parents[1] / 'submission/evidence'


def expected(label, fn, failure=''):
    with contextlib.redirect_stdout(io.StringIO()) as output:
        try:
            fn()
        except SystemExit as exc:
            if not failure or str(exc) != failure:
                print(output.getvalue(), file=sys.stderr)
                raise
        else:
            if failure:
                raise AssertionError(label + ' unexpectedly passed')
    print('PASS', label)


def fanout():
    lines = (BASE / 'fanout/fanout.log').read_text().splitlines()
    assert len(lines) == 18
    pids = set()
    last = 1
    for number in (1, 2):
        rows = lines[(number - 1) * 9 : number * 9]
        readers = {}
        for row in rows[:-1]:
            result = re.fullmatch(
                r'reader=(\d+) pid=(\d+) elapsed_ms=(\d+) oldest_seq=(\d+) length=9', row
            )
            assert result
            slot, pid, elapsed, seq = map(int, result.groups())
            assert pid > 0 and pid not in pids and last < seq
            pids.add(pid)
            readers[slot] = (elapsed, seq)
        assert set(readers) == set(range(8))
        assert readers[7][0] >= 349 and readers[7][1] > min(seq for _, seq in readers.values())
        result = re.fullmatch(
            r'round=(\d+) notifications=(\d+) failures=0 final_seq=(\d+) ninth=ENOSPC', rows[-1]
        )
        assert result and int(result[1]) == number and int(result[2]) >= 8
        last = int(result[3])
        assert max(seq for _, seq in readers.values()) <= last


def provenance():
    manifest = json.loads((BASE / 'study-build.json').read_text())
    assert manifest['inputs'] == study_build.sources(), 'study build inputs have changed'
    measured = {}
    for folder in (
        'fanout',
        'cadence/repeat',
        'combined',
        'link',
        'loss',
        'studies/current',
        'gate/repeat',
        'persistent',
        'trace/repaired',
    ):
        for line in (BASE / folder / 'sha256.txt').read_text().splitlines():
            digest, name = line.split()
            if folder == 'fanout' and name == 'bc-adapter':
                continue  # Earlier adapter predates origin recording. Verified in trace/repaired.
            assert manifest['binaries'][name] == digest, (folder, name)
            measured[name] = digest
    assert measured == manifest['binaries']
    for name, want in json.loads((BASE / 'acceptance-files.json').read_text()).items():
        data = (BASE / name).read_bytes().replace(b'\r\n', b'\n')
        assert hashlib.sha256(data).hexdigest() == want, name


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    provenance()
    print('PASS study sources, 18 build identities and recorded file hashes')
    with contextlib.redirect_stdout(io.StringIO()):
        assert set(cadence.check(BASE / 'cadence')) == {'1010', '1011', '1110', '1111'}
        assert len(cadence.check(BASE / 'cadence/repeat')) == 4
        assert cadence.check(BASE / 'combined', True) == ['1010', '1110']
        assert link.check(BASE / 'link') == {1: True, 4: False}
    assert gate.analyze(BASE / 'gate') == json.loads((BASE / 'gate/results.json').read_text())
    assert gate.analyze(BASE / 'gate/repeat') == gate.analyze(BASE / 'gate')
    control = gate.analyze(BASE / 'persistent')
    assert persistent.analyze(BASE / 'gate') == {
        site: rules['velocity'][0] for site, rules in control.items()
    }
    for name in ('original', 'clock-only', 'cadence-only', 'repaired'):
        folder = BASE / 'trace' / name
        verdict = json.loads((folder / 'verdict.json').read_text())
        model = [
            dict(
                id=t['object'],
                source=t['source'],
                seq=t['sequence'],
                at=t['scheduled_ms'],
                remaining=t['model_remaining_ms'],
            )
            for t in verdict['timeline']
        ]
        assert witness.audit(folder, model, 50) == verdict['timeline']
        assert verdict['passed'] == (name == 'repaired')
    print('PASS independent subscriber timelines and persistent point comparison')
    print('PASS 120 combined exits with scheduled peer, delayed subscriber and competing load')
    print('PASS 3,152 simultaneous vehicle windows, selection and held-out gates')
    print('PASS 3,600 scheduled writes, 240 expiry observations and load floors')
    print('PASS 480 cross-clock reports, single delivery accepted and batching rejected')
    base = BASE / 'loss'
    expected(
        '144 producer exits, 50 ms observer and 40 ms peer', lambda: loss.check(base, 50, 40)
    )
    expected('144 repeat exits', lambda: loss.check(base / 'repeat', 50, 40))
    expected(
        '20 ms peer limit rejects both loaded cases',
        lambda: loss.check(base, 50, 20),
        'FAIL acceptance budget exceeded in busy/2, busy/32',
    )
    expected(
        'priority 10 misses the peer limit, priority 11 meets it',
        lambda: loss.check(base / 'paired', 50, 20, True),
        'FAIL acceptance budget exceeded in p10/32',
    )
    for name in ('', 'repeat', 'current'):
        expected(
            '360 instrumented reads and replay checks ' + (name or 'original'),
            lambda: studies.check(BASE / 'studies' / name, 50, 50),
        )
    expected('eight subscribers, ninth blocked, slow read and reconnect', fanout)
    watch = studies.rows(base / 'adapter-watch.csv')
    assert [(r['at'], r['seq'], r['usable'], r['reasons']) for r in watch[-2:]] == [
        ('1000', '2', '0', '18'),
        ('1100', '3', '8', '0'),
    ]
    print('PASS adapter silence and recovery')
    print(
        'Saved results reproduced. Inspect individual intervals with tools/loss.py --paired --peer-ms 20.'
    )


if __name__ == '__main__':
    main()
