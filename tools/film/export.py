"""Render a deterministic 1080p master from the offline demo. No running VM needed."""

from pathlib import Path
import argparse
import base64
import subprocess
import time
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[2]
folder = root / 'tools' / 'film'
dest = root / 'build'
dest.mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument('--ffmpeg', default='ffmpeg')
parser.add_argument('--fps', type=int, default=30)
parser.add_argument('--start', type=int, default=0)
parser.add_argument('--end', type=int, default=138)
parser.add_argument('--out', default='BlindClock-Demo.mp4')
args = parser.parse_args()
fps = args.fps
first = args.start * fps
last = args.end * fps
assert 0 <= first < last <= 138 * fps
cmd = [
    args.ffmpeg,
    '-y',
    '-loglevel',
    'error',
    '-f',
    'image2pipe',
    '-framerate',
    str(fps),
    '-vcodec',
    'mjpeg',
    '-i',
    'pipe:0',
    '-ss',
    str(args.start),
    '-i',
    str(folder / 'score.m4a'),
    '-map',
    '0:v',
    '-map',
    '1:a',
    '-t',
    str(args.end - args.start),
    '-c:v',
    'libx264',
    '-threads',
    '6',
    '-preset',
    'veryfast',
    '-crf',
    '16',
    '-vf',
    'scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p',
    '-color_primaries',
    'bt709',
    '-colorspace',
    'bt709',
    '-color_trc',
    'bt709',
    '-c:a',
    'copy',
    '-metadata',
    'title=BlindClock | The hidden crossing',
    '-movflags',
    '+faststart',
    str(dest / (args.out + '.partial.mp4')),
]
if args.start == 0 and args.end == 138:
    at = cmd.index('-map')
    cmd[at:at] = [
        '-f',
        'ffmetadata',
        '-i',
        str(folder / 'chapters.ffmeta'),
        '-map_metadata',
        '2',
        '-map_chapters',
        '2',
    ]
with sync_playwright() as p:
    b = p.chromium.launch(
        args=['--allow-file-access-from-files', '--disable-background-timer-throttling']
    )
    page = b.new_page(viewport={'width': 1600, 'height': 900})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto((folder / 'index.html').as_uri())
    page.wait_for_function(
        "['lab','fault'].every(id=>document.getElementById(id).readyState>=2)"
    )
    page.evaluate('document.fonts.ready')
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    started = time.monotonic()
    try:
        for idx in range(first, last, 6):
            if errors:
                raise ValueError(errors)
            # Advance by source timestamps. Browser stalls cannot change the edit.
            batch = page.evaluate(
                """async ([i,end,fps])=>{
                const images=[]
                for(let k=i;k<end;k++){
                    await renderFrame(k/fps)
                    images.push(canvas.toDataURL('image/jpeg',.97).split(',')[1])
                }
                return images
            }""",
                [idx, min(idx + 6, last), fps],
            )
            for enc in batch:
                proc.stdin.write(base64.b64decode(enc))
            if (idx - first) % (fps * 6) == 0:
                print(
                    f'{idx/fps:.1f}s of {args.end}s rendered, elapsed {time.monotonic()-started:.1f}s',
                    flush=True,
                )
    finally:
        proc.stdin.close()
        status = proc.wait()
        b.close()
    if status:
        raise SystemExit(status)
(dest / (args.out + '.partial.mp4')).replace(dest / args.out)
print(dest / args.out)
