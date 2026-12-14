"""Create local archives from an explicit source tree and verified movie. No VM files."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
out = root / 'build'
out.mkdir(exist_ok=True)
source = out / 'BlindClock-source.zip'
judges = out / 'BlindClock-Judges.zip'
directories = ['src', 'include', 'tests', 'tools', 'examples', 'submission', 'docs']
extensions = {
    '.py',
    '.js',
    '.c',
    '.h',
    '.html',
    '.sh',
    '.md',
    '.csv',
    '.gz',
    '.txt',
    '.jpg',
    '.png',
    '.json',
    '.jsonl',
    '.log',
    '.ffmeta',
    '.m4a',
    '.mp4',
}
files = [
    root / name
    for name in [
        '.gitattributes',
        '.gitignore',
        'LICENSE',
        'Makefile',
        'README.md',
        'blindclock.cmd',
        'Live-Testbed.cmd',
    ]
]
for directory in directories:
    for p in sorted((root / directory).rglob('*')):
        if p.is_file() and p.suffix in extensions and '__pycache__' not in p.parts:
            if p.is_symlink() or not p.resolve().is_relative_to(root / directory):
                raise ValueError(p)
            files.append(p)


def package(path, extras):
    tmp = path.with_suffix('.partial')
    with ZipFile(tmp, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        checks = []
        for p in [*files, *extras]:
            name = 'BlindClock/' + p.relative_to(root).as_posix() if p in files else p.name
            data = p.read_bytes()
            if b'-----BEGIN ' + b'OPENSSH PRIVATE KEY-----' in data:
                raise ValueError(p)
            archive.writestr(name, data)
            checks.append(sha256(data).hexdigest() + '  ' + name + '\n')
        archive.writestr('SHA256SUMS.txt', ''.join(checks))
        if extras:
            archive.writestr(
                'START-HERE.txt',
                'BlindClock | QNX 8.0\n\nExtract the archive first.\n'
                '1. Watch BlindClock-Demo.mp4 (2:18). Captions are built in.\n'
                '2. Open BlindClock-Interactive.html in Edge or Chrome. No network needed.\n'
                '   Inspect QNX session jumps to actual recorded faults. Try the junction lab to compare sites and timeout rules.\n'
                '3. See BlindClock/docs/TESTBED.md for live QNX controls on Windows and VMware.\n'
                '4. BlindClock/docs/VALIDATION.md explains the metrics, limits and dataset credits.\n'
                '5. BlindClock/submission contains the voiceover script, project description and evidence.\n',
            )
    with ZipFile(tmp) as archive:
        assert archive.testzip() is None
        for line in archive.read('SHA256SUMS.txt').decode().splitlines():
            digest, name = line.split('  ', 1)
            assert sha256(archive.read(name)).hexdigest() == digest
        print(path.name, len(archive.namelist()), 'entries verified')
    tmp.replace(path)


package(source, [])
if '--source-only' not in sys.argv:
    movie = out / 'BlindClock-Demo.mp4'
    ffmpeg = sys.argv[1] if len(sys.argv) > 1 else 'ffmpeg'
    run = subprocess.run(
        [
            ffmpeg,
            '-hide_banner',
            '-xerror',
            '-i',
            movie,
            '-map',
            '0:v:0',
            '-map',
            '0:a:0',
            '-progress',
            'pipe:1',
            '-f',
            'null',
            'NUL',
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert '1920x1080' in run.stderr and 'stereo' in run.stderr
    assert set(re.findall(r'Chapter #0:(\d+):', run.stderr)) == {str(i) for i in range(11)}
    assert 'frame=4140\n' in run.stdout and 'progress=end' in run.stdout
    package(
        judges,
        [
            movie,
            out / 'BlindClock-Interactive.html',
            out / 'BlindClock-Testbed.html',
            out / 'BlindClock-Cover.jpg',
        ],
    )
