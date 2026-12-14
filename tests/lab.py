"""Browser acceptance. Optional --live starts and stops the local Windows bridge."""

import json
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = None
data = json.loads((root / 'tools/cases.js').read_text().split('=', 1)[1].split(';')[0])
assert len(data['city']) == len(data['crossing']) == 27
for a, b in zip(data['crossing'], data['city']):
    assert not a['outside'] and a['n'] == len(a['frames'])
    assert all(abs(f[1] - f[4]) <= f[5] + 0.002 for f in a['frames'])
    assert b['n'] == 1156 - b['lag'] // 100 - 3
    assert all(0 <= e <= u <= b['n'] for e, u in zip(b['miss'], b['used']))
try:
    url = (root / 'tools/lab.html').as_uri()
    if '--live' in sys.argv:
        server = subprocess.Popen(
            [sys.executable, 'tools/windows.py', sys.argv[-1], '--serve-only'],
            cwd=root,
            stdout=subprocess.PIPE,
            text=True,
        )
        assert 'Open' in server.stdout.readline()
        url = 'http://127.0.0.1:8787/'
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=dict(width=1380, height=920), device_scale_factor=0.7)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_function("document.querySelectorAll('#scores tr').length===3")
        assert not page.locator('#timing').is_visible()
        page.click('#results > summary')
        page.select_option('#trial', index=2)
        assert page.eval_on_selector('#trial', 'e=>e.selectedIndex') == 2
        assert page.locator('#timing tr').count() == 3
        selected = page.inner_text('#chosen')
        page.fill('#threshold', '2000')
        assert 'Exploring' in page.inner_text('#uncertainty')
        page.click('#match')
        assert page.inner_text('#chosen') == selected
        page.select_option('#bound', '-1')
        assert 'bootstrap' in page.inner_text('#uncertainty')
        page.select_option('#bound', '400')
        assert '2,206,432' in page.inner_text('#paircount')
        page.select_option('#site', 'i-80')
        assert '19,180' in page.inner_text('#compare')
        page.select_option('#site', 'peachtree')
        assert '594,113' in page.inner_text('#paircount')
        page.select_option('#bias', '-400')
        assert 'No shared' in page.inner_text('#paircount')
        page.select_option('#bias', '')
        page.select_option('#baseline', 'acceleration')
        assert '6,650' in page.inner_text('#compare')
        page.select_option('#baseline', 'velocity')
        assert '402' in page.inner_text('#scores')
        page.select_option('#clock', index=2)
        page.wait_for_function("document.querySelector('#scores').textContent.includes('365')")
        assert '676' in page.inner_text('#scores')
        (root / 'build').mkdir(exist_ok=True)
        page.select_option('#site', '')
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=root / 'build/lab.png', full_page=True)
        page.click('#play')
        page.wait_for_function("document.querySelector('#time').textContent!='2.00 s'")
        page.click('#play')
        for width in (375, 800, 1280):
            page.set_viewport_size(dict(width=width, height=850))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors, errors
        print(page.inner_text('#mode'), 'passed')
        browser.close()
finally:
    if server:
        server.terminate()
        server.wait()
