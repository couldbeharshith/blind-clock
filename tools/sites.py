"""Repeat the Atlanta study in isolated directories with the same deployed binary."""

import csv
import gzip
from hashlib import sha256
from pathlib import Path
import subprocess as sp

SITES = ('lankershim', 'us-101', 'i-80')


def replicate(guest, ssh, opts, ip, out):
    remote = '/tmp/blindclock'
    scp = [ssh / 'scp.exe', '-O', *opts]
    # Check the guest copy against the previously measured binary.
    image = out / 'checked-fleet'
    sp.run([*scp, 'root@' + ip + ':' + remote + '/bc-fleet', image], check=True)
    digest = sha256(image.read_bytes()).hexdigest()
    if digest + '  bc-fleet' not in (out / 'sha256.txt').read_text().splitlines():
        raise ValueError('Verify and deploy bc-fleet first')
    for name in SITES:
        folder = out / name
        folder.mkdir(exist_ok=True)
        data = Path('tests', name + '.csv.gz')
        target = remote + '/' + name
        guest('mkdir -p ' + target)
        (folder / 'fleet.csv').write_bytes(gzip.decompress(data.read_bytes()))
        sp.run([*scp, folder / 'fleet.csv', 'root@' + ip + ':' + target + '/'], check=True)
        for file, flag in [('scores', ''), ('audit', ' --audit')]:
            result = guest('cd ' + target + ' && ../bc-fleet' + flag).stdout
            (folder / (file + '.csv.gz')).write_bytes(gzip.compress(result.encode(), mtime=0))
        print('PASS QNX replay', name, digest, flush=True)


def summarize(folder, cutoffs):
    with gzip.open(folder / 'scores.csv.gz', 'rt') as f:
        scores = [r for r in csv.DictReader(f) if r['method'] == 'velocity']
    assert len(scores) == 45
    result = {
        key: sum(int(row[key]) for row in scores)
        for key in ('n', 'paired', 'baseline_miss', 'bc_miss', 'live_outside')
    }
    with gzip.open(folder / 'audit.csv.gz', 'rt') as f:
        audit = list(csv.DictReader(f))
    assert len(audit) == 400 * 42 * 2
    for bound in (-1, 400):
        result[bound] = {}
        for cutoff in (-1, cutoffs[bound]['cutoff']):
            subset = [
                row
                for row in audit
                if int(row['bound']) == bound and int(row['cutoff_ms']) == cutoff
            ]
            assert len(subset) == len({r['vehicle'] for r in subset}) == 400
            totals = [
                sum(int(r[k]) for r in subset) for k in ('n', 'issued', 'miss', 'escapes')
            ]
            assert totals[0] == result['n'] == 1614000 and totals[2] <= totals[1] <= totals[0]
            result[bound][cutoff] = totals
    assert result[-1][-1][3] == result['live_outside']
    return result
