"""Prepare three site replications. Adapted FHWA NGSIM data, CC BY-SA 3.0."""

import csv
import gzip
from collections import defaultdict
from pathlib import Path
import subprocess as sp
from prepare_fleet import window

starts = {'lankershim': 1118935680200, 'us-101': 1118846979700, 'i-80': 1113433135300}


def prepare(site, start):
    temp = Path('build') / (site + '.download.csv')
    temp.parent.mkdir(exist_ok=True)
    if not temp.exists():
        url = (
            'https://data.transportation.gov/resource/8ect-6jqj.csv?'
            '$select=vehicle_id,frame_id,global_time,global_x,global_y'
            f'&$where=location=%27{site}%27%20and%20vehicle_id%20between%201%20and%20900'
            f'%20and%20global_time%20between%20{start}%20and%20{start+899999}&$limit=900000'
        )
        part = temp.with_suffix('.partial')
        sp.run(
            ['curl.exe', '-fsSL', '--retry', '2', '--compressed', url, '-o', part], check=True
        )
        part.replace(temp)
    tracks = defaultdict(list)
    with temp.open() as f:
        data = csv.reader(f)
        next(data)
        for k, frame, time, x, y in data:
            tracks[int(k)].append((int(frame), int(time), float(x), float(y)))
    assert sum(map(len, tracks.values())) < 900000
    chosen = [(k, w) for k in sorted(tracks) if (w := window(tracks[k]))]
    print(site, len(chosen), 'eligible')
    assert len(chosen) >= 400
    csv_data = ''.join(
        f'{k},{f},{x:.3f},{y:.3f}\n' for k, w in chosen[:400] for f, t, x, y in w
    )
    Path('tests', site + '.csv.gz').write_bytes(gzip.compress(csv_data.encode(), mtime=0))


if __name__ == '__main__':
    for site, start in starts.items():
        prepare(site, start)
