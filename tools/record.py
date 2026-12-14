"""Optional local screen recording. Run after verification with no other daemon or bridge."""

from pathlib import Path
import subprocess, sys
from playwright.sync_api import sync_playwright
import windows as w

ip = str(w.ipaddress.IPv4Address(sys.argv[1]))
server = subprocess.Popen(
    [sys.executable, 'tools/windows.py', ip, '--serve-only'], stdout=subprocess.PIPE, text=True
)
try:
    assert 'Open' in server.stdout.readline()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        size = dict(width=1440, height=900)
        ctx = browser.new_context(
            viewport=size, record_video_dir='build/footage', record_video_size=size
        )
        page = ctx.new_page()
        page.goto('http://127.0.0.1:8787/')
        page.wait_for_selector('#scores td')
        page.add_style_tag(content="""
        body{padding-bottom:130px}
        #caption{position:fixed;inset:auto 0 0;background:#113639;color:#fff;
          text-align:center;font:600 26px/1.4 Segoe UI;padding:24px;z-index:5}
        #terminal{position:fixed;inset:0;background:#102d35;color:#fff;padding:9% 8%;
          font:25px/1.8 Consolas;white-space:pre-wrap}
        #terminal b{font:600 48px Segoe UI;color:#8bebcc}""")
        page.evaluate("document.body.appendChild(document.createElement('div')).id='caption'")

        def caption(line, seconds=0):
            page.locator('#caption').evaluate('(e,t)=>e.textContent=t', line)
            page.wait_for_timeout(seconds * 1000)

        def seek(ms):
            page.evaluate("""ms=>{stop();show(frames.findIndex(f=>f[0]===ms))}""", ms)

        seek(2000)
        caption("The car can’t see the cyclist. The last report is already four metres off.", 4)
        seek(600)
        caption(
            "A roadside sensor sends positions. Watch the disk grow when the radio cuts out."
        )
        page.click('#play')
        page.wait_for_timeout(1900)
        seek(2500)
        caption(
            "New reports restore precision. The orange disk marked uncertainty during the outage.",
            4,
        )
        caption("Now the sender clock runs 400 ms fast. QNX recomputes both experiments.")
        page.select_option('#clock', index=2)
        page.wait_for_function("document.querySelector('#scores').textContent.includes('365')")
        page.wait_for_timeout(4000)
        page.evaluate("document.querySelector('section').scrollIntoView()")
        caption("On a recorded Atlanta drive, BlindClock withheld 473 of 1,149 estimates.", 5)
        caption("On 676 shared predictions, errors over two metres fell from 12 to one.", 5)
        caption("Six reference points still escaped the disks. Motion assumptions matter.", 4)
        page.evaluate("""()=>{const e=document.createElement('div');e.id='terminal';
        e.innerHTML='<b>When a producer disappears</b><pre style="font:inherit;white-space:pre-wrap"></pre>';
        document.body.appendChild(e)}""")

        def log(text):
            page.locator('#terminal pre').evaluate('(e,t)=>e.textContent+=t', text)

        caption(
            "Live SSH session. A QNX producer submits a report, then exits without disconnecting."
        )
        log('$ uname -a\n$ ./blindclockd &\n$ ./bc-fault\n\n')
        proc = subprocess.Popen(
            [
                w.ssh / 'ssh.exe',
                '-i',
                w.key,
                '-o',
                'IdentitiesOnly=yes',
                '-o',
                'BatchMode=yes',
                '-o',
                'StrictHostKeyChecking=yes',
                '-o',
                'UserKnownHostsFile=build/known',
                '-c',
                'aes128-ctr',
                '-o',
                'MACs=hmac-sha2-256',
                'root@' + ip,
                'set -e; cd /tmp/blindclock; test ! -e /dev/name/local/blindclock.v2; uname -a; '
                './blindclockd & s=$!; trap \'kill "$s"\' EXIT; sleep 1; kill -0 "$s"; ./bc-fault',
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        for line in proc.stdout:
            log(line)
        assert proc.wait() == 0
        page.wait_for_timeout(3200)
        caption(
            "No polling. Monotonic timer pulses expire the report while possible occupancy remains.",
            5,
        )
        page.evaluate(
            "document.querySelector('#terminal').remove();window.scrollTo(0,document.body.scrollHeight)"
        )
        caption(
            "Three measured trials. One virtual CPU, 128 source slots and a competing CPU worker.",
            4,
        )
        page.select_option('#trial', index=1)
        caption(
            "Raising the reader priority by one level cuts tail latency under contention.", 4
        )
        page.select_option('#trial', index=2)
        caption(
            "These are measured round trips. A virtual machine cannot establish a deadline guarantee.",
            4,
        )
        page.evaluate("window.scrollTo(0,0)")
        seek(2000)
        caption(
            "BlindClock on QNX 8.0. When the radio goes silent, uncertainty stays visible.", 5
        )
        video = page.video
        ctx.close()
        video.save_as('build/BlindClock.webm')
        browser.close()
finally:
    server.terminate()
    server.wait()
