# BlindClock

BlindClock is a QNX 8.0 service for testing what a shuttle’s software does when a roadside sensor goes silent. It expires precise positions, retains possible occupancy and measures when a subscriber learns about the loss.

[![BlindClock demo cover](docs/cover.jpg)](https://github.com/couldbeharshith/blind-clock/releases/download/v1.0.0/BlindClock-Demo.mp4)

**[Download the 2:18 demo](https://github.com/couldbeharshith/blind-clock/releases/download/v1.0.0/BlindClock-Demo.mp4)** · **[Interactive player](https://github.com/couldbeharshith/blind-clock/releases/download/v1.0.0/BlindClock-Interactive.html)** · **[Full judging kit](https://github.com/couldbeharshith/blind-clock/releases/download/v1.0.0/BlindClock-Judges.zip)**

Open the downloaded player in Chrome or Edge. Jump to **Producer exit** to watch a sensor go silent, then **Which repair works?** to compare four QNX runs. Choose **Try the junction lab** to change timing faults offline.

[Read the project story](submission/DEVPOST.md) · [Build a QNX client](docs/CODELAB.md) · [Reproduce the results](docs/RUN.md)

**Test your own feed** · With GCC and Python, run `python tools/diagnose.py examples/adapter.csv --min-ms 100 --max-gap-ms 600`. The first failure identifies object 17 and a clock-limited report. Substitute `examples/adapter-repaired.csv` to verify the fix. [Input and CI contract](docs/ACCEPTANCE.md#test-a-custom-file).

**[Start with the depot acceptance case](docs/DEPOT.md)** · A fictional integration brief with four real QNX captures. Check which repair restores the feed and why the subscriber was never the bottleneck.

**[Diagnose a feed from capture to subscriber](docs/DIAGNOSE.md)** · Follow object 17 from a zero lifetime through a producer outage to a verified repair. One command accepts your own CSV, checks it on the host and measures a fresh QNX subscriber.

**Verify offline** · Run `python tools/acceptance.py` with Python 3.11+ to check the recorded QNX results, including the configurations expected to fail.

| Integration question | Evidence and next action |
|---|---|
| Can a 10 Hz adapter buffer four reports? | [Windows to QNX timing](docs/LINK-RESULTS.md). All reports were precise, yet batching missed 180 of 240 host receipt deadlines. Flushing individually missed none. |
| Does producer death disrupt another feed? | [Run the acceptance drill](docs/ACCEPTANCE.md). Compare two launch priorities over six pairs, inspect the exact failed intervals and [bring your own CSV](examples/adapter.csv). |
| Should both threads run at higher priority? | [Fixed 50 Hz releases](docs/CADENCE-RESULTS.md) met both deadlines at default priority in all six blocks. The producer-exit workload above behaves differently. |
| Does the alert rule transfer to another road? | [Simultaneous traffic replay](docs/GATE-RESULTS.md). On US 101 the disk warned for 62 of 62 entries, a persistent point for 60 and dropping for 12. At Lankershim the disk exceeded the alert budget. |
| What does keeping expired reports cost? | [Study the warning queue](docs/STUDIES.md). Retention bought 0.50 s mean lead and added 385.2 false object-seconds across 100 virtual scenes. Both policies caught all 59 eligible entries. |

This is a trusted integration bench for shuttle engineers. Motion is replayed or simulated. There is no vehicle control interface.

**How long can a vehicle still use a report from around a blind corner?**

A roadside unit sees a cyclist moving across a junction at 5 m/s. A message arrives 50 ms later. Even at constant speed, a controller using the reported point directly could already be 25 cm off. Now let the radio go silent. Deleting the marker hides the very uncertainty the vehicle needs to know about.

BlindClock runs on **QNX SDP 8.0 x86_64**. Native message passing and a monotonic pulse timer keep perception aging when the reporting process disappears. A report may be too old to locate a cyclist precisely and still represent possible occupancy.

**Watch the [2:18 guided demo](tools/film/index.html)** from a local checkout in Chrome or Edge. Follow the hidden cyclist, step through the QNX producer-exit test, then open the junction lab from the player. Sound is optional. [Build a single-file player or MP4](tools/film/README.md).

**Try it locally** · Open [Junction lab](tools/lab.html) from a checkout. Set packet delay and clock ahead to 400 ms each, and outage to 800 ms. Scrub to 2 seconds. The stale marker is four metres off. Compare the recorded Atlanta drive below the map, then switch clock error back to 100 ms to see where the baseline catches up.

**Measured on QNX** · Across three trials with a competing CPU worker, increasing the reader priority by one level changed p99 round-trip time from 9.745–10.038 ms to 0.167–0.306 ms. The native producer-exit test verified autonomous expiry, retained occupancy and recovery. [Methods, limitations and raw logs](docs/VALIDATION.md)

**Run a failure drill** · [Live testbed](docs/TESTBED.md) on Windows 11 and VMware. Stop a real QNX producer. Watch object 17 lose precision while object 23 keeps tracking. Reconnect the sensor without restarting the daemon. Try a clock fault, a contradictory peer or a competing CPU worker.

![A QNX roadside process has stopped and the report has expired](submission/evidence/expired.png)

**Challenge the result** · The lab includes 1,600 vehicle windows from four traffic sites. On 2,206,432 frames where both methods made a prediction, the velocity baseline exceeded two metres of error 40,871 times and BlindClock 3,862 times. BlindClock issued estimates on 34.6% of the full set. The paired gain came entirely from fast clocks. A [speed-aware rule](docs/STUDIES.md) beat BlindClock on Atlanta and covered less than 0.4% on the freeway holdouts. Test a stronger comparison by adjusting the timeout while keeping the position predictor identical. [Where it wins and where it fails](docs/VALIDATION.md)

## Architecture

```text
Local LiDAR / camera       Peer vehicle / roadside unit
          \                    /
     Adapter supplies a common frame, IDs and clock bounds
                       |
      bc_report → bc_call() / MsgSend             QNX 8.0
                       |
         blindclockd / MsgReceive ← 20 ms monotonic pulse
                       |
       order checks → disks → validity → corridor sweep
                       |
            ranked snapshot / MsgReply  →  registered pulses → bc-live → SSH → Windows
                /                \
    bc-watch (native)      bc-demo → JSONL → offline viewer
```

The service owns all mutable state. A single receive loop serializes client messages and pulses. A disappearing producer cannot stop the daemon from aging its last report. All model storage is fixed in size. A client can also embed [the model](src/engine.c) directly on QNX.

* **Where could the object be?** Each source gets a reachable disk covering clock ambiguity, initial error, velocity error and bounded acceleration. Conflicting locations stay separate.
* **When does a report expire?** A closed-form solution finds the precision deadline. Source silence, an upper age limit and low confidence can shorten it. The clock diagnostic estimates how much lifetime exact midpoint timing could recover.
* **What needs attention first?** A two-second sweep checks possible corridor entry, including motion between samples. A stable priority queue and bit flags explain the order.
* **What is unknown?** The service returns two 32 × 16 bitmaps. Even if every report expires, potential occupancy survives and the entire field becomes unknown.
* **What happened on the target?** The service counts received pulses, autonomous expirations and maximum observed pulse gap. The offline inspector steps through actual replies. No browser library or web service is required.

## Start here

Use [Windows 11 and VMware Workstation](docs/RUN.md) to configure the SDK and choose a free VMnet8 address. Example for the test host

```powershell
.\blindclock.cmd 192.168.249.71 --setup --vmrun "F:\Apps\VMware\vmrun.exe" --serve
```

After deployment, double-click [Live-Testbed.cmd](Live-Testbed.cmd) on this Windows host to reopen a stopped bridge while the guest is still running. Other hosts should update the example address first. Open the [live testbed](http://127.0.0.1:8787/live) to start the sensors. The [local lab](http://127.0.0.1:8787/) recomputes both experiments on QNX over SSH. Offline mode uses [captured results](tools/cases.js). For the separate IPC scenario, open [Trace inspector](tools/replay.html) and select [demo.jsonl](submission/evidence/demo.jsonl). Inspect the conflicting locations, clock spike and recovery.

| Need | Read |
|---|---|
| Deployment, dependencies, manual demo | [Run guide](docs/RUN.md) |
| C interface, flags, mathematics and limits | [Integration and model](docs/API.md) |
| Add a native subscriber | [QNX codelab](docs/CODELAB.md) |
| Test design, evidence and failure cases | [Validation](docs/VALIDATION.md) |
| Submission draft, category and video plan | [Devpost](submission/DEVPOST.md) |

The prototype uses synthetic observations, recorded windows from 1,601 vehicle tracks across four sites, externally associated IDs and a configurable corridor. It does not control vehicles or establish safety. [MIT](LICENSE) covers the software. The US DOT NGSIM extract and derived trajectory data are [CC BY-SA 3.0](docs/VALIDATION.md#data-credit). Obtain QNX separately.
