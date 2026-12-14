"""Make a self-contained interactive HTML, including the local recorded lab."""

import base64
import html
import json
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
out = root / 'build'
out.mkdir(exist_ok=True)


def source(name):
    return (here / name).read_text(encoding='utf-8')


def inline(doc, name, actual=None):
    code = source(actual or name)
    assert '</script' not in code
    return doc.replace(f'<script src="{name}"></script>', f'<script>{code}</script>')


page = source('index.html')
for name, mime in [
    ('lab.mp4', 'video/mp4'),
    ('fault.mp4', 'video/mp4'),
    ('score.m4a', 'audio/mp4'),
]:
    data = base64.b64encode((here / name).read_bytes()).decode()
    page = page.replace(f'src="{name}"', f'src="data:{mime};base64,{data}"')
records = [
    json.loads(s) for s in (root / 'submission/evidence/live.jsonl').read_text().splitlines()
]
replay = source('../live.html').replace(
    '<script>',
    '<script>window.recorded='
    + json.dumps(records, separators=(',', ':'))
    + ';</script><script>',
    1,
)
(out / 'BlindClock-Testbed.html').write_text(replay, encoding='utf-8')
page = page.replace(
    '<button id="try">', '<button id="session">Inspect QNX session</button><button id="try">'
)
page = page.replace(
    '<script src="../cases.js">',
    '<script>window.embeddedSession='
    + json.dumps(replay).replace('<', r'\u003c')
    + '</script><script src="../cases.js">',
)
lab = inline(source('../lab.html'), 'cases.js', '../cases.js')
lab = inline(lab, 'film/study.js', 'study.js')
lab = lab.replace('<!doctype html>', '<!doctype html><base target="_blank">')
lab = json.dumps(lab).replace('<', r'\u003c')
page = page.replace(
    '<script src="../cases.js">',
    '<script>window.embeddedLab=' + lab + '</script><script src="../cases.js">',
)
for name in ['../cases.js', 'study.js', 'street.js', 'film.js', 'player.js']:
    page = inline(page, name)
notes = html.escape(
    '\n\n'.join(
        (root / 'docs' / n).read_text(encoding='utf-8') for n in ('VALIDATION.md', 'TESTBED.md')
    )
)
license_text = html.escape((root / 'LICENSE').read_text(encoding='utf-8'))
page = page.replace(
    '<a target="_blank" rel="noopener" href="../../docs/VALIDATION.md">Methods &amp; data credits</a>',
    '<button onclick="document.getElementById(\'notes\').showModal()">Methods &amp; data credits ↗</button>',
)
page = page.replace(
    '</main>',
    f'''</main>
<dialog id="notes" style="border:0;border-radius:8px;padding:24px;max-width:min(850px,93vw);background:#f0f3ee;color:#102237">
<form method="dialog"><button style="background:#102237;color:white">Close</button></form>
<p>Trajectories adapted from <a style="color:#046c5b" href="https://doi.org/10.21949/1504477">US DOT FHWA NGSIM</a>,
<a style="color:#046c5b" href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>.</p>
<pre style="white-space:pre-wrap;overflow-wrap:anywhere;font:16px/1.5 Arial">{notes}\n\n{license_text}</pre></dialog>''',
)
(out / 'BlindClock-Interactive.html').write_text(page, encoding='utf-8')
