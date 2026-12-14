"""End-to-end test. Browser actions must change the actual guest process state."""

import json
from threading import Thread
from playwright.sync_api import sync_playwright


def check(server, out):
    out.mkdir(exist_ok=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.live.record = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            size = dict(width=1260, height=750)
            context = browser.new_context(
                viewport=size, record_video_dir=out, record_video_size=size
            )
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.set_default_timeout(5500)
            page.goto('http://127.0.0.1:8787/live')

            def wait(condition):
                page.wait_for_function("sample && (" + condition + ")")

            wait('sample.objects.length===2 && !sample.degraded')
            initial = page.evaluate('sample')
            page.wait_for_timeout(2100)
            page.click('#road')
            wait('!sample.processes[0][0] && sample.expires && sample.impaired===1')
            wait('sample.objects.find(o=>o.id===17).flags&2')
            assert page.inner_text('#b') == 'Tracking'
            page.screenshot(path=out / 'expired.png')
            page.wait_for_timeout(2600)
            page.click('#road')
            wait('!sample.degraded')
            assert page.evaluate('sample.processes[0][0]') not in (
                0,
                initial['processes'][0][0],
            )
            page.wait_for_timeout(3900)
            page.screenshot(path=out / 'live.png')
            page.click('#skew')
            wait(
                'sample.objects.some(o=>o.disks.some(d=>d.source===0 && d.age>=1300 && !d.left))'
            )
            page.click('#skew')
            wait('!sample.degraded')
            page.click('#conflict')
            wait('sample.objects.some(o=>o.flags&4)')
            page.click('#conflict')
            wait('!sample.degraded')
            for id, cond in [
                ('short', 'sample.length===9'),
                ('wide', 'sample.width===7'),
                ('normal', 'sample.width===3.5 && sample.length===20'),
            ]:
                page.click('#' + id)
                wait(cond)
            page.click('#load')
            wait('sample.processes[3][0]>0')
            page.wait_for_timeout(1200)
            page.click('#load')
            wait('!sample.processes[3][0]')
            for id in ('peer', 'lidar'):
                page.click('#' + id)
                wait('sample.impaired===1 && sample.objects.some(o=>o.flags&2)')
                page.click('#' + id)
                wait('!sample.degraded')
            assert (
                page.evaluate("fetch('/control/-peer',{method:'POST'}).then(r=>r.status)")
                == 403
            )
            assert (
                page.evaluate(
                    "fetch('/control/bogus',{method:'POST',headers:{'X-BlindClock':'2'}}).then(r=>r.status)"
                )
                == 409
            )
            result = page.evaluate('sample')
            assert result['failures'] == 0 and result['expires'] >= 3
            assert result['daemon'] == initial['daemon'] and result['ticks'] > initial['ticks']
            page.set_viewport_size(dict(width=390, height=900))
            assert page.evaluate('document.documentElement.scrollWidth<=390')
            context.set_offline(True)
            page.wait_for_function('!sample')
            assert page.is_disabled('#road')
            context.set_offline(False)
            wait('!sample.degraded')
            assert not errors, errors
            print(
                'PASS live QNX controls',
                {
                    k: result[k]
                    for k in ('ticks', 'notices', 'failures', 'expires', 'late', 'worst')
                },
            )
            with server.live.lock:
                (out / 'live.jsonl').write_text(
                    ''.join(
                        json.dumps(s, separators=(',', ':')) + '\n' for s in server.live.record
                    ),
                    newline='\n',
                )
            # Simulate an orderly supervisor loss independently of browser network loss.
            with server.live.lock:
                server.live.record = None
            server.live.close()
            page.wait_for_function('!sample')
            assert page.is_visible('#retry')
            page.click('#retry')
            wait('!sample.degraded && sample.objects.length===2')
            assert page.evaluate('sample.daemon') != initial['daemon']
            assert not errors, errors
            print('PASS supervisor reconnect')
            context.close()
            path = page.video.path()
            path.replace(out / 'live.webm')
            browser.close()
    finally:
        server.shutdown()
        thread.join()
