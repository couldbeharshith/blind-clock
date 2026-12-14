"""Filter guest kernel scheduling events. Keep original cycle stamps and event order."""

import csv
import gzip
import json
import re
import subprocess as sp


def capture(guest, ssh, opts, endpoint, build, out):
    script = build / 'schedule.sh'
    script.write_text((build.parent / 'tools/schedule.sh').read_text(), newline='\n')
    scp = [ssh / 'scp.exe', '-O', *opts]
    sp.run([*scp, script, endpoint], check=True)
    log = guest('cd /tmp/blindclock && sh schedule.sh').stdout
    (out / 'schedule.log').write_text(log)
    summary = {}
    for trial, daemon, worker, reader in re.findall(r'trial (\w+) (\d+) (\d+) (\d+)', log):
        name = trial + '.kev'
        sp.run([*scp, endpoint + name, build / name], check=True)
        roles = {daemon: 'daemon', worker: 'worker', reader: 'reader'}
        raw = sp.check_output(['traceprinter', '-f', build / name]).decode('latin1')
        counts = {role: {} for role in roles.values()}
        with gzip.open(out / (trial + '.csv.gz'), 'wt', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['cycle_hex', 'cpu', 'role', 'event', 'pid', 'tid', 'priority'])
            for stamp, cpu, event, pid, tid, priority in re.findall(
                r't:(0x[\da-fA-F]+) CPU:(\d+)\s+THREAD\s*:(TH\w+)\s+pid:(\d+) tid:(\d+)(?: priority:(\d+))?',
                raw,
            ):
                if pid not in roles:
                    continue
                role = roles[pid]
                writer.writerow([stamp, cpu, role, event, pid, tid, priority])
                if event == 'THRUNNING':
                    counts[role][priority] = counts[role].get(priority, 0) + 1
        print(trial, counts)
        if not all(counts.values()):
            raise ValueError('missing scheduled process')
        summary[trial] = counts
    if set(summary) != {'normal', 'priority'}:
        raise ValueError('missing trace')
    (out / 'running.json').write_text(json.dumps(summary, indent=2))
