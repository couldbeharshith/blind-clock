"""Optional browser UI smoke test with two synthetic frames, independent of QNX."""

import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

empty = dict(
    event="UI fixture",
    time=0,
    tracks=[],
    unknown=[0xFFFFFFFF] * 16,
    possible=[0] * 16,
    degraded=1,
    result="read",
    pulses=0,
    gap=0,
    skipped=0,
    expiredIdle=0,
)
disk = dict(
    source="Fixture",
    x=12,
    y=1,
    r=2,
    left=0,
    age=[10, 20],
    latency=[5, 15],
    seq=1,
    syncGain=250,
    budget=1.5,
)
track = dict(id=5, entry=0, flags=130, priority=10, disks=[disk])
example = dict(empty, time=50, event="UI fixture <b>literal</b>", tracks=[track])
payload = "\n".join(map(json.dumps, [empty, example])).encode()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(error))
    page.set_content((Path(__file__).resolve().parents[1] / "tools/replay.html").read_text())
    page.set_input_files(
        "#file", dict(name="fixture.jsonl", mimeType="text/plain", buffer=payload)
    )
    page.click("#next", timeout=3000)
    assert "Expired" in page.inner_text("#cards")
    assert "+250 ms" in page.inner_text("#cards")
    assert page.inner_text("#title") == example["event"]
    for width in [1440, 375]:
        page.set_viewport_size(dict(width=width, height=850))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#prev")
    assert "all cells unknown" in page.inner_text("#cards")
    page.click("#play")
    page.wait_for_function("document.querySelector('#next').disabled", timeout=3000)
    assert not errors, errors
    browser.close()
    print("Viewer smoke test passed")
