# Run a failure drill on QNX 8.0

**Use case** · Before deploying a shuttle at a blind depot exit, a systems engineer wants to test what clients see if the roadside sensor disappears. A retained possible obstacle, a lost precision flag and an unaffected second track are three different answers the client needs at the same time.

[Windows and VMware setup](RUN.md) · [QNX C interface](API.md) · [Native tests](VALIDATION.md)

## A one-minute demonstration

Run the bridge on the Windows host from the repository root. Substitute your guest address and vmrun path. The first command builds, tests and serves. If the guest already has this build deployed, use the second command instead.

```powershell
.\blindclock.cmd 192.168.249.71 --setup --vmrun "F:\Apps\VMware\vmrun.exe" --serve
.\blindclock.cmd 192.168.249.71 --serve-only
```

Open [Live testbed](http://127.0.0.1:8787/live). The first visit starts one supervisor over SSH, one daemon and three independent QNX producers. All visitors share this test session. The producers simulate inputs in a common frame. The PIDs, clocks, IPC exchanges, scheduling and failures come from the guest.

| Intervention | What to check |
|---|---|
| Stop Roadside | Its PID disappears. The old report stays visible, its radius grows and its lifetime reaches zero. Object 17 degrades while LiDAR continues tracking 23. |
| Restart Roadside | The producer PID changes. The daemon PID and expiry count persist. |
| +600 ms clock | A replacement producer sends a fast timestamp with a deliberately loose ±1,800 ms bound. Reset the source. The ordering check can reject the first corrected reports until their capture times catch up. |
| Peer +6 m | Fresh reports can disagree. Watch for a conflict and two separate locations. Reset before the next test. |
| Switch between 9 m and 20 m | The crossing is at x = 12 m. Compare entry predictions while the sources stay healthy. The wide preset doubles full width to 7 m. |
| CPU load | A QNX worker competes for one vCPU for up to 30 seconds. Stop it early with the same button. The single read value is a sample. Use the repeated benchmark for timing claims. |

![Recorded stop and expiry](../submission/evidence/expired.png)

The browser polls a loopback bridge. Only fixed commands pass through the supervisor's stdin. Native change notifications and a heartbeat every fifth timer pulse drive the observer. If no sample arrives for 800 ms the bridge stops returning the old sample. A disconnected browser dims the display and disables controls. Reconnect after restoring SSH. End the bridge with Ctrl+C before running any other daemon tests. Sensor processes use ordered sequence numbers across restarts.

The offline player has **Inspect QNX session**. Scrub the captured [JSON Lines](../submission/evidence/live.jsonl) without a VM. Controls that would issue real commands are disabled. The junction lab separately runs two deterministic replays on the guest or reads the offline matrix.

## Reproduce the instrumented run

Use a Windows SDP command prompt with Python 3.13, Playwright and Chromium installed. From PowerShell, load the SDP through cmd.exe as below. Use your actual paths. Stop the bridge first.

```powershell
cmd /d /c 'call C:\qnx800\qnxsdp-env.bat && py -3.13 tools\windows.py 192.168.249.71 --setup --vmrun F:\Apps\VMware\vmrun.exe --trace --export --sites --live-test'
py -3.13 tools/film/evidence.py
```

The first command refreshes offline lab data, deploys all programs and writes the raw evidence under build/results. The second validates the logs and replaces the published evidence and study.js. To retain the published results, use a separate checkout. For a test-only run omit --export and the second command.

* [schedule.sh](../tools/schedule.sh) records separate, instrumented contention trials. [kernel.py](../tools/kernel.py) uses the SDP traceprinter to select guest thread events by PID. The two compressed CSVs contain cycle stamps, CPU, process roles, event names, PID, TID and priority when present. Keep the raw KEV files locally for deeper inspection. Event counts are neither elapsed time nor a count of completed requests.
* [live_check.py](../tools/live_check.py) drives the browser, checks guest process state, exercises loss of connectivity and verifies rejection of unauthorized or unknown controls. It also records the desktop session for the film.
* [fleet.c](../tests/fleet.c) runs on the guest with a deterministic clock. The study separates trajectory error from execution speed. The full-table benchmark uses actual monotonic time.

## Data provenance

[prepare_fleet.py](../tools/prepare_fleet.py) downloads two Peachtree subsets from the [US DOT FHWA NGSIM dataset](https://doi.org/10.21949/1504477). The [400-window extract](../tests/fleet.csv), adapted trajectory data and derived study data are available under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The extraction keeps ID, frame and global coordinates. It omits vehicle 352, discards ambiguous frames and takes the first 100 consecutive observations with 100 ms spacing and steps below 12 feet, for the first 400 eligible IDs in ascending order. Selection does not inspect predictor errors. Each window spans 9.9 seconds between endpoints. The checked-in CSV makes the recorded benchmark reproducible without a dataset download.


The [replication extractor](../tools/prepare_sites.py) uses the same [NGSIM collection](https://data.transportation.gov/Automobiles/Next-Generation-Simulation-NGSIM-Vehicle-Trajector/8ect-6jqj) accessed 14 December 2026. For [Lankershim](../tests/lankershim.csv.gz), [US 101](../tests/us-101.csv.gz) and [I-80](../tests/i-80.csv.gz), select IDs 1–900 within the first 900 seconds at each site. Apply the same continuity and displacement rule to select 400 windows per site. Each compressed CSV contains ID, frame, global X and global Y in feet. These adaptations and derived study results are [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Use **--deployed --sites** to repeat the additional sites on a verified running guest without rebuilding. The runner uses isolated subdirectories for the three inputs. Rebuilding the evidence requires the complete set of captures, including --sites. See [validation](VALIDATION.md) for definitions and the two frozen timeout choices.
