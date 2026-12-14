# Interactive player

Open index.html from a checkout using Chrome or Edge. Click Play, use the chapter menu or scrub to any point. Space toggles playback, the arrow keys move five seconds and F toggles fullscreen when the canvas has focus. The junction lab can be opened and closed without losing your position. It uses the recorded matrix. See [the Windows guide](../../docs/RUN.md) for live recomputation.

## What is measured

The opening is a custom overhead reconstruction of the synthetic junction using the 400 ms transport delay, +100 ms clock error and 800 ms outage from [the lab](../cases.js). Positions are interpolated for animation. The 50 ms replay samples determine expiry. The comparison at 0:38 holds age fixed and changes clock uncertainty. The circles are possible regions under explicit motion assumptions.

The testbed and producer-exit panels use recordings from [live_check.py](../live_check.py) and the native producer-exit test on the verified guest. The SSH terminal panel displays captured command output. The timeline is explanatory and uses nominal pulse spacing. The three-disk panel illustrates [the joint-intersection regression](../../tests/model.c). The latency panel reads the same timing matrix as the lab. See the [data credit, protocol and limitations](../../docs/VALIDATION.md). The study covers 1,600 vehicle windows from four traffic sites with injected timing faults. The grid shows endpoint displacement, one mark per window. At 1:45 the film compares four [recorded QNX trials](../../docs/DEPOT.md) for a fictional depot. The lab’s midpoint-timeout experiment holds out 200 vehicles from threshold selection.

The lab also includes an individual drive from tests/peachtree.csv. U.S. DOT Federal Highway Administration, [NGSIM](https://doi.org/10.21949/1504477), 2016. Peachtree vehicle 352, frames 2225–3380, and 400 other vehicles from tests/fleet.csv plus the three replication extracts in tests/*.csv.gz. Converted to a JavaScript array for playback. The extract and adapted trajectory data are [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The illustrations and instrumental score were created for BlindClock.

## Build the offline player

Run the following commands from the repository root with Python 3.11 or later. Packaging uses the standard library. The browser checks require Playwright and Chromium.

```powershell
python tools/film/package.py
python -m pip install playwright
python -m playwright install chromium
python tools/film/check.py
```

Open `build/BlindClock-Interactive.html` in Chrome or Edge. The recorded session is read-only. For live controls follow the [testbed guide](../../docs/TESTBED.md).
