"""Exercise the source and portable presentations without a VM or network."""

from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
out = here.parents[1] / 'build'
with sync_playwright() as p:
    browser = p.chromium.launch()
    crossing = browser.new_page(offline=True)
    crossing.goto((out / 'blind-clock/index.html').as_uri())
    crossing.get_by_text('4.01 m off').wait_for(timeout=5000)
    assert not crossing.locator('video').count()
    crossing.select_option('#clock', index=2)
    assert not crossing.locator('#presets [aria-pressed=true]').count()
    for label, distance in [('Clear', '0.40'), ('Delayed', '1.76'), ('Dropout', '4.01')]:
        crossing.get_by_role('button', name=label).click()
        assert crossing.inner_text('#presets [aria-pressed=true]') == label
        assert crossing.inner_text('#error') == distance + ' m off'
        assert crossing.inner_text('#time') == '2.00 s'
    crossing.uncheck('#area')
    crossing.fill('#seek', '37')
    assert 'precision left' in crossing.inner_text('#life')
    for width in (320, 390, 800, 1366):
        crossing.set_viewport_size({'width': width, 'height': 800})
        assert crossing.evaluate('document.documentElement.scrollWidth <= innerWidth')
    crossing.close()
    for file in (here / 'index.html', out / 'BlindClock-Interactive.html'):
        page = browser.new_page(viewport=dict(width=1440, height=900), offline=True)
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(file.as_uri())
        page.wait_for_function(
            "document.getElementById('fault').readyState>=2 && document.getElementById('lab').readyState>=2"
        )
        assert page.locator('#chapter option').count() == 11
        page.click('#play')
        page.wait_for_function("document.querySelector('audio').currentTime>0.15")
        # Expiry and radius must advance together, even between captured frames.
        assert page.evaluate(
            """() => window.cases.crossing[13].frames.slice(0,-1).every((frame,i)=>{
            const shown=replay(550+i*50+49)
            return shown[5]===frame[5] && shown[6]===frame[6]
        })"""
        )
        page.click('#sound')
        assert page.evaluate("document.getElementById('score').muted")
        page.click('#play')
        for i in range(11):
            page.select_option('#chapter', index=i)
            assert page.evaluate('indexAt(current)') == i
        page.evaluate("jump(75)")
        page.wait_for_function("!document.getElementById('fault').seeking")
        page.click('#try')
        lab = page.frame_locator('#experimentframe')
        lab.locator('#clock').select_option(index=2)
        lab.locator('#results > summary').click()
        assert '676' in lab.locator('#paired').inner_text()
        assert '365' in lab.locator('#scores').inner_text()
        page.click('#back')
        assert page.evaluate("current===75 && !playing")
        for width in (375, 810, 1366):
            page.set_viewport_size({'width': width, 'height': 812})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.evaluate('jump(137.8)')
        page.click('#play')
        page.wait_for_function("document.getElementById('play').textContent==='Replay'")
        page.click('#play')
        assert page.evaluate('current<1')
        page.evaluate("pause()")
        page.locator('#film').focus()
        page.keyboard.press('ArrowRight')
        assert page.evaluate("current>=5")
        page.keyboard.press('ArrowLeft')
        assert page.evaluate("current<1")
        if file.parent == out:
            page.click('#session')
            lab.locator('#scrub').wait_for()
            assert lab.locator('#road').is_disabled()
            lab.locator('#scrub').fill('40')
            lab.locator('select').select_option(label='Conflicting peer')
            assert 'conflict' in lab.locator('#a').inner_text().lower()
            lab.locator('select').select_option(label='Expiry')
            assert 'Expired' in lab.locator('#a').inner_text()
            assert 'recorded' in lab.locator('#status').inner_text().lower()
            page.click('#back')
            page.click('#try')
            lab.locator('#clock').wait_for()
            page.click('#back')
        assert not errors, errors
        print('PASS', file.name)
        page.close()
    browser.close()
