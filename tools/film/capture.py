"""Trim the live check recording and capture a fresh SSH fault test."""

import argparse, ipaddress, subprocess as sp, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
import windows as w

p = argparse.ArgumentParser()
p.add_argument('ip', type=ipaddress.IPv4Address)
p.add_argument('--ffmpeg', default='ffmpeg')
args = p.parse_args()


def trim(source, offset, duration, name):
    sp.run(
        [
            args.ffmpeg,
            '-loglevel',
            'error',
            '-y',
            '-ss',
            str(offset),
            '-i',
            source,
            '-t',
            str(duration),
            '-vf',
            'fps=24',
            '-an',
            '-c:v',
            'libx264',
            '-g',
            '12',
            '-crf',
            '14',
            '-pix_fmt',
            'yuv420p',
            '-movflags',
            '+faststart',
            here / name,
        ],
        check=True,
    )


trim(w.out / 'live.webm', 0.85, 9.45, 'lab.mp4')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    size = dict(width=1280, height=614)
    ctx = browser.new_context(viewport=size, record_video_dir=w.out, record_video_size=size)
    page = ctx.new_page()
    page.set_content("""<style>body{background:#102d35;color:white;margin:38px 52px}
    b{font:600 46px Segoe UI;color:#8bebcc}pre{font:25px/1.72 Consolas;white-space:pre-wrap}</style>
    <b>When a producer disappears</b><pre>$ uname -a
$ ./blindclockd &amp;
$ ./bc-fault

</pre>""")
    page.wait_for_timeout(500)
    proc = sp.Popen(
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
            'root@' + str(args.ip),
            'set -e; exec 2>&1; cd /tmp/blindclock; test ! -e /dev/name/local/blindclock.v2; uname -a; '
            './blindclockd & s=$!; trap \'kill "$s"\' EXIT; sleep 1; kill -0 "$s"; ./bc-fault',
        ],
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
    )
    for line in proc.stdout:
        print(line.strip())
        page.locator('pre').evaluate('(e,t)=>e.textContent+=t', line)
    assert proc.wait() == 0 and 'PASS producer exit' in page.inner_text('pre')
    page.wait_for_timeout(4500)
    ctx.close()
    trim(page.video.path(), 0.28, 6.4, 'fault.mp4')
    browser.close()
