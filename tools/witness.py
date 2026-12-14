"""Join native PUTs to independent registered observations by receipt and source identity."""

import json
import hashlib
import ipaddress
import math
import subprocess
import uuid
import studies
import study_build

ROOT = studies.ROOT


def key(r):
    return int(r['id']), int(r['source']), int(r['seq'])


def fingerprint(folder):
    names = ('input.csv', 'events.csv', 'puts.csv', 'origin.txt', 'build.json', 'sha256.txt')
    return {
        n: hashlib.sha256((folder / n).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        for n in names
    }


def seal(folder):
    with (folder / 'capture.json').open('x') as f:
        json.dump(fingerprint(folder), f, indent=2)


def collect(ip, folder, path, verdict):
    ip = ipaddress.IPv4Address(ip)
    folder.mkdir(parents=True, exist_ok=False)
    files = [ROOT / 'build' / n for n in ('blindclockd', 'bc-adapter', 'bc-witness')]
    study_build.prepare(folder, files, 'diagnose.sh')
    studies.write_manifest(files, folder)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != verdict['sha256']:
        raise ValueError('Input changed after model analysis')
    (folder / 'input.csv').write_bytes(raw.replace(b'\r\n', b'\n'))
    opts = studies.pinned_options()
    host = 'root@' + str(ip)
    remote = '/tmp/trace-' + uuid.uuid4().hex
    cmd = ['ssh', *opts, host]
    subprocess.run([*cmd, 'mkdir ' + remote], cwd=ROOT, check=True)
    try:
        subprocess.run(
            [
                'scp',
                '-O',
                *opts,
                *files,
                folder / 'input.csv',
                'tools/diagnose.sh',
                host + ':' + remote + '/',
            ],
            cwd=ROOT,
            check=True,
        )
        duration = int(float(studies.rows(folder / 'input.csv')[-1]['at'])) / 1000
        subprocess.run(
            [*cmd, f'cd {remote} && chmod +x blindclockd bc-* && sh diagnose.sh'],
            cwd=ROOT,
            check=True,
            timeout=duration + 30,
        )
        subprocess.run(
            [
                'scp',
                '-O',
                *opts,
                *[
                    host + ':' + remote + '/' + n
                    for n in ('puts.csv', 'events.csv', 'origin.txt')
                ],
                folder,
            ],
            cwd=ROOT,
            check=True,
        )
        seal(folder)
    finally:
        # Unique directory created above. Only remove the named trace payload from the guest.
        subprocess.run(
            [*cmd, f'cd {remote} && rm -f input.csv events.csv puts.csv origin.txt'],
            cwd=ROOT,
            check=True,
        )


def audit(folder, model, limit):
    if limit < 0:
        raise ValueError('Expected a nonnegative subscriber budget')
    if fingerprint(folder) != json.loads((folder / 'capture.json').read_text()):
        raise ValueError('Capture files differ from recorded checksums')
    inputs = studies.rows(folder / 'input.csv')
    origin = int((folder / 'origin.txt').read_text().strip().removeprefix('origin='))
    puts = studies.rows(folder / 'puts.csv')
    observations = studies.rows(folder / 'events.csv')
    if len(puts) != len(inputs) or len(puts) != len(model) or not puts or origin < 0:
        raise ValueError('Incomplete native PUT trace')
    events = {key(r): r for r in observations}
    if len(events) != len(observations):
        raise ValueError('Duplicate expiry')
    last = {}
    decisions = []
    previous = 0
    last_read = 0
    for event in observations:
        if int(event["read"]) < last_read:
            raise ValueError("Subscriber time regressed")
        last_read = int(event["read"])
    for p, m, raw in zip(puts, model, inputs):
        ident = key(p)
        at = int(p['at'])
        receipt = int(p['dispatch'])
        left = int(p['remaining'])
        if (
            ident != key(m)
            or at != int(m['at'])
            or receipt < max(previous, at)
            or not 0 <= left <= 750
            or (bool(int(p['usable']) & (1 << ident[1])) != bool(left))
        ):
            raise ValueError('Inconsistent native PUT order or identity')
        previous = receipt
        prior = last.get(ident[:2])
        if prior is not None:
            prior['next_dispatch_ms'] = receipt
        d = dict(
            object=ident[0],
            source=ident[1],
            sequence=ident[2],
            scheduled_ms=at,
            model_remaining_ms=int(m['remaining']),
            dispatch_ms=receipt,
            native_remaining_ms=left,
            deadline_ms=receipt + left,
            next_dispatch_ms=None,
        )
        last[ident[:2]] = d
        decisions.append(d)
        event = events.pop(ident, None)
        if event:
            wake, read, done = [int(event[k]) - origin for k in ('wake', 'read', 'done')]
            bit = 1 << ident[1]
            if (
                int(event['receipt']) != origin + receipt
                or not 0 <= wake <= read <= done
                or read < receipt + left
                or not int(event['reasons']) & 2
                or not int(event['observed']) & bit
                or int(event['usable']) & bit
                or int(event['degraded']) != 1
                or not math.isfinite(float(event['radius']))
                or float(event['radius']) < 0
            ):
                raise ValueError('Inconsistent expiry or retained observation')
            nominal = at - int(float(raw['age']))
            bound = int(float(raw['bound']))
            early = nominal - bound
            latest = min(nominal + bound, receipt)
            age = (read - early) / 1000
            speed = math.hypot(float(raw['vx']), float(raw['vy']))
            radius = (
                float(raw['pos_err'])
                + speed * (latest - early) / 2000
                + age * float(raw['vel_err'])
                + 0.5 * age * age * float(raw['accel'])
            )
            if not math.isclose(radius, float(event['radius']), abs_tol=1e-8):
                raise ValueError('Retained disk disagrees with input and guest timing')
            d.update(
                wake_ms=wake,
                read_ms=read,
                completed_ms=done,
                lag_ms=done - receipt - left,
                reasons=int(event['reasons']),
                radius_m=float(event['radius']),
            )
    if events:
        raise ValueError('Unmatched subscriber event')
    for d in decisions:
        after = d['next_dispatch_ms']
        if 'lag_ms' in d:
            if after is not None and d['read_ms'] > after:
                raise ValueError('Stale READ after replacement')
            d['status'] = 'late' if d['lag_ms'] > limit else 'observed'
        elif after is not None and after <= d['deadline_ms']:
            d['status'] = 'replaced'
        else:
            d['status'] = 'inconclusive'
    return decisions


def join(verdict, folder, limit):
    verdict['violations'] = list(verdict['violations'])
    rows = audit(folder, verdict.pop('model_rows'), limit)
    verdict['scope'] = 'model and QNX subscriber'
    verdict['subscriber_limit_ms'] = limit
    verdict['timeline'] = rows
    verdict['native_read_lag_ms'] = max(
        (r['lag_ms'] for r in rows if 'lag_ms' in r), default=None
    )
    for r in rows:
        after = r['next_dispatch_ms']
        if after is not None:
            for reason, deadline in [
                ('native_gap', r['dispatch_ms'] + verdict['max_gap_ms']),
                ('native_precision_gap', r['deadline_ms']),
            ]:
                if after > deadline:
                    verdict['violations'].append(
                        dict(
                            object=r['object'],
                            source=r['source'],
                            sequence=r['sequence'],
                            reason=reason,
                            deadline_ms=deadline,
                            observed_ms=after,
                        )
                    )
        if (
            r['status'] in ('late', 'inconclusive')
            or r['native_remaining_ms'] < verdict['min_ms']
        ):
            verdict['violations'].append(
                dict(
                    object=r['object'],
                    source=r['source'],
                    sequence=r['sequence'],
                    reason=(
                        'subscriber_' + r['status']
                        if r['status'] in ('late', 'inconclusive')
                        else 'native_lifetime'
                    ),
                    deadline_ms=r['deadline_ms'],
                    observed_ms=r.get('completed_ms', r['dispatch_ms']),
                )
            )
    gaps = [
        r['next_dispatch_ms'] - r['dispatch_ms']
        for r in rows
        if r['next_dispatch_ms'] is not None
    ]
    reasons = {v['reason'] for v in verdict['violations']}
    verdict['checks'] = dict(verdict['checks'])
    verdict['checks'].update(
        dispatch_gap=dict(
            status='unchecked' if not gaps else 'fail' if 'native_gap' in reasons else 'pass',
            maximum_ms=max(gaps, default=None),
            pairs=len(gaps),
        ),
        native_precision=dict(
            status='fail' if reasons & {'native_lifetime', 'native_precision_gap'} else 'pass',
            minimum_ms=min(r['native_remaining_ms'] for r in rows),
        ),
        subscriber=dict(
            status=(
                'inconclusive'
                if 'subscriber_inconclusive' in reasons
                else 'fail' if 'subscriber_late' in reasons else 'pass'
            ),
            maximum_ms=verdict['native_read_lag_ms'],
        ),
    )
    verdict['passed'] = not verdict['violations'] and verdict['native_read_lag_ms'] is not None
    verdict['first'] = min(verdict['violations'], key=lambda r: r['observed_ms'], default=None)
    return verdict
