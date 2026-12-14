"""Bind a fresh study build to source, compiler invocation and pre-transfer bytes."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'build/study-build.json'


def sources():
    paths = [ROOT / 'Makefile']
    for directory in ('examples', 'include', 'src', 'tests'):
        paths.extend(
            sorted(p for p in (ROOT / directory).iterdir() if p.suffix in ('.c', '.h'))
        )
    return {
        p.relative_to(ROOT)
        .as_posix(): sha256(p.read_bytes().replace(b'\r\n', b'\n'))
        .hexdigest()
        for p in paths
    }


def build():
    before = sources()
    result = subprocess.run(
        ['make', '-B', 'studies'], cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE
    )
    lines = [s.strip() for s in result.stdout.splitlines() if ' -o build/' in s]
    names = [s.split(' -o build/')[1].split()[0] for s in lines]
    if not names or any(not s.startswith('qcc -Vgcc_ntox86_64 ') for s in lines):
        raise RuntimeError('Expected QNX x86_64 compilation commands')
    compiler = subprocess.run(
        ['qcc', '-Vgcc_ntox86_64', '--version'],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    if before != sources():
        raise RuntimeError('Source changed during compilation')
    manifest = dict(
        inputs=before,
        commands=lines,
        compiler=(compiler.stdout or compiler.stderr).splitlines()[0],
        binaries={n: sha256((ROOT / 'build' / n).read_bytes()).hexdigest() for n in names},
    )
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
    print('Verified build', manifest['compiler'], len(names), 'programs')


def prepare(folder, files, script):
    if not MANIFEST.exists():
        raise RuntimeError('Run python tools/study_build.py in the SDK prompt before capture')
    manifest = json.loads(MANIFEST.read_text())
    if manifest['inputs'] != sources():
        raise RuntimeError('Source changed. Run python tools/study_build.py before capture')
    for p in files:
        if sha256(p.read_bytes()).hexdigest() != manifest['binaries'].get(p.name):
            raise RuntimeError('Stale or missing build for ' + p.name)
    manifest['launcher'] = {script: sha256((ROOT / 'tools' / script).read_bytes()).hexdigest()}
    (folder / 'build.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    build()
