# BlindClock

**A useful lifetime for every object report, even when the radio goes quiet.**

**Category** · Automotive & Mobility

**Evidence** · [Native runs](../docs/VALIDATION.md) · [Interactive comparison](../tools/lab.html) · [Windows reproduction](../docs/RUN.md)

## Which repair should the depot test?

[Depot 17](../docs/DEPOT.md) is a fictional integration request with real QNX measurements. Object 17’s first roadside report had no precision left. Its next report expired at 850 ms and the [independent subscriber](evidence/trace/original/events.csv) confirmed it at 862 ms. The next update arrived at 1,100 ms. A faster reader could not close that gap.

| Change | Minimum lifetime | Longest dispatch interval | Worst subscriber lag | Decision |
|---|---:|---:|---:|---|
| Original | 0 ms | 1,000 ms | 12 ms | Reject |
| Clock bound only | 750 ms | 1,000 ms | 9 ms | Reject |
| Cadence only | 0 ms | 500 ms | 19 ms | Reject |
| Both | 750 ms | 500 ms | 14 ms | Accept for this bench |

The scenario requires 100 ms lifetime, at most 600 ms between updates and 50 ms to observe expiry. Verify the saved failure and repair with `python tools/acceptance.py`. The [custom CSV workflow](../docs/DIAGNOSE.md) runs the same decision on your input.

## Inspiration and problem

A van blocks the view of a junction. A roadside unit sees a cyclist and sends a position. The vehicle sees the message arrive, but when did the sensor see the cyclist? At 5 m/s a 400 ms delay is two metres of travel even before the cyclist accelerates. A dot at the original location suggests precision the receiver no longer has. Removing the dot after a timeout can make the display look reassuring just when the receiver knows least.

BlindClock asks where the cyclist could be now, how long the information can still support a decision and what remains unknown after it expires.

A shuttle integration engineer needs two answers before connecting hardware. How quickly will a consumer see a lost feed? Will the remaining feeds still meet their deadlines? BlindClock gives that engineer an instrumented failure drill with a reproducible pass or fail.

## What it does

The service receives timestamped observations from local and remote adapters. It turns bounded clock error into a range of plausible ages. Each report gets a moving disk, a precision budget and a countdown. A roadside unit and a peer vehicle can disagree without their positions being averaged into a fictitious midpoint.

A two-second corridor sweep ranks objects for attention using possible entry time, source health and remaining lifetime. The result includes a map of possible occupancy and a separate map of unknown space. An expired source can still represent a potential obstacle. A client sees explicit degradation during silence. No API declares the road clear.

The junction demo injects a duplicate, a reordered packet, a missing sequence, contradictory positions, clock uncertainty, a link outage and an old report arriving after the outage. The native monitor shows service decisions. A local browser inspector lets a reviewer step through those same replies after capture.

## How it was built

The engine uses bounded C data structures and a single state owner on QNX 8.0. Producers and consumers are separate processes. Synchronous messaging gives each caller a snapshot evaluated at dispatch. A monotonic timer sends pulses to the same receive loop so time advances even when clients disappear. A late pulse causes a fresh clock reading, preventing the engine from undercounting elapsed time by counting ticks.

The model projects bounded acceleration and velocity error, solves for the first precision-budget crossing and accounts for movement between prediction samples. The offline inspector reads JSON Lines and performs no risk scoring. [Integration contract and derivation](../docs/API.md) · [Build and run](../docs/RUN.md)

## What makes it different

A fixed timeout treats equal-age packets alike. BlindClock can give them different useful lifetimes because a fast-moving object magnifies synchronization error. The clock diagnostic answers a second question. If capture time were known exactly at the midpoint of the feasible interval, how many useful milliseconds might come back? The answer helps an engineer distinguish a synchronization problem from a motion or silence limit. The estimate never changes the real decision.

The design also separates **individual source validity** from **scene integrity**. Two timely reports can still conflict. A late report can remain useful for identifying potential risk after losing precision. Those distinctions are visible in the API, map and replay.

## Challenges, accomplishments and lessons

* **A clock offset can put the nominal timestamp in the future.** The engine intersects the capture interval with what was possible at receipt. Only an entirely future interval is rejected.
* **A test can accidentally cause the behavior it claims to observe.** Reading a snapshot ages the reports. The IPC test therefore waits without polling and checks a dedicated pulse-only expiration counter.
* **Fusion can erase the disagreement that matters.** Separate source disks preserve provenance and leave the gap between disjoint reports visible. The bounded representation makes storage and loop limits inspectable.
* **Timing affects the experiment itself.** Reviewing the scenario caught a simulated clock-error report that could regress the sender timestamp. The scenario now separates that event from the reordering test.

* **Three sensors can all agree in pairs and still be inconsistent.** We reproduced that failure with three circles on QNX. The engine now checks their joint intersection and retains every hypothesis when no shared point exists.

## What we measured

**Decide where to enable alerts.** We selected a 900 ms warning horizon on I-80 under a 5% false-warning time limit. In [simultaneous traffic on held-out roads](../docs/GATE-RESULTS.md), retention warned for 62 of 62 eligible US 101 entries versus 12 when dropping expired reports. The cost was two additional false ticks. A persistent point warned for 60 with fewer false alerts, so most of the gain comes from retaining information. The same rule failed on Lankershim with 10.98% false-warning time. These are virtual zones with injected silence. The evidence supports site-specific testing.

**Trace a failure to its cause.** Our [independent subscriber](../docs/DIAGNOSE.md) saw object 17 expire 12 ms after deadline. Delivery was fast enough. The producer left a 250 ms hole in precision. A corrected fixture bridged that hole. The same command accepts an integration team’s CSV and returns a JSON decision.

**Flush each report.** We measured Windows-to-QNX delivery against a [written 10 Hz bench protocol](../docs/LINK-RESULTS.md). Every report had at least 398 ms of precision left at dispatch. Holding four reports per flush still missed 180 of 240 next-frame deadlines. Flushing individually missed zero of 240. The clocks and transport were real. The motion came from recorded trajectories.

**Test the other feed too.** In [six pairs of full-table trials](../docs/ACCEPTANCE.md) with 144 distinct producer exits across 12 daemon batches, every registered observer confirmed lost precision within 50 ms of the deadline. At client priority 10, 258 of 2,189 peer completion gaps exceeded 20 ms. At priority 11, none of 2,039 did. That setting raised the whole client. With a [fixed 50 Hz schedule](../docs/CADENCE-RESULTS.md) and no process launches, default priorities met the limits. These are measured test-bench outcomes on one virtual CPU.

**Retained uncertainty has a price.** In 100 [virtual junctions](../docs/STUDIES.md) built from measured displacements, dropping and retaining expired reports both caught all 59 eligible entries during outages. Retention gave half a second more mean lead while adding 385.2 false object-seconds. We use the queue for investigation. No braking decision follows from it.

In [the live testbed](../docs/TESTBED.md), we stopped and replaced three simulated sensor processes on QNX. The daemon retained its PID. Our observer received 168 registered pulse notifications without a delivery failure. The largest observed delay in detecting a report expiry was 18 ms. Each object has a separate health flag. An unaffected LiDAR track continued updating while a roadside report expired.

We ran the same QNX executable against 1,600 vehicle windows from Peachtree, Lankershim, US 101 and I-80. On 2,206,432 shared predictions, the velocity baseline made 40,871 errors over two metres. BlindClock made 3,862. It withheld 65.4% of all estimates. All 37,009 net fewer paired errors came from fast sender clocks. At zero offset the methods tied. With perfectly known packet ages, velocity made fewer large errors than BlindClock across all four sites combined.

Could a timeout alone explain this? In Atlanta we tested 41 cutoffs. We gave both rules identical projected positions and one ±400 ms clock bound. On 200 vehicles held out from timeout selection, a fixed 200 ms rule exceeded two metres on 11.63% of issued predictions. BlindClock did so on 0.094%, with lower coverage at 14.0% versus 17.1%. The [interactive study](../tools/lab.html) lets reviewers test all 41 cutoffs. These are repeated traffic replays from one road with synthetic timing faults.

A [speed-aware cutoff](../docs/STUDIES.md) beat BlindClock in Atlanta, issuing 120,338 predictions with 85 large errors versus 113,114 with 106. Its coverage fell below 0.4% on both freeway holdouts. A site-specific timeout needs testing when the operating environment changes.

On a separate recorded Atlanta vehicle trajectory, we injected 400 ms of transport delay, a clock 400 ms fast and repeated 800 ms outages. On 676 shared predictions, a velocity predictor with a 500 ms cutoff exceeded two metres of error 12 times. BlindClock exceeded it once. BlindClock withheld 473 of 1,149 predictions, and six reference positions escaped its disks. Reducing skew to 100 ms produced a tie on 980 shared predictions. This is one drive with synthetic timing faults. [Data, credit and limitations](../docs/VALIDATION.md#data-credit)

On one QNX virtual CPU under contention, raising the client priority from 10 to 11 brought p99 full-table round-trip latency from 9.745–10.038 ms to 0.167–0.306 ms in three trials. The maximum observed pulse gap reached 29 ms. The reader fetched 128 source slots per call. In separate kernel traces the daemon ran at the elevated reader priority while the worker stayed at 10.

## Potential impact and next steps

A shuttle developer could use the service at blind depot exits to study when a vehicle loses useful information from an infrastructure camera. A roadside operator could replay the same events to compare improvements in synchronization and update frequency. The real-time requirement is concrete. When a producer disappears, the receiver still needs a timely change in perception status.

Next steps are authenticated sensor adapters, measured clock bounds, moving ego frames, calibrated policies and physical sensor trials. The current prototype uses a synthetic crossing, recorded traffic from four sites and a configurable corridor. It has no vehicle control interface and makes no claim of collision prevention or functional safety certification.

## Technologies and development assistance

QNX Everywhere, QNX SDP 8.0, qcc for x86_64, VMware Workstation, C11, QNX native IPC, monotonic timers, GNU Make, Windows 11, SSH, Python, HTML Canvas and JavaScript. Codex assisted with implementation, test design, static review and documentation. Runtime decisions use explicit motion bounds and policy rules. No inference service or trained model is required.

## QNX implementation evidence

[Watch the guided demonstration](../tools/film/index.html) from a local checkout. The interactive version includes the offline lab. The screen recordings show the Windows host communicating with the QNX guest.

| Time | What to watch | Source |
|---|---|---|
| 0:00 | A van hides the cyclist. The last position is 4.01 m off after 850 ms. | [Crossing scenario](../src/lab.c) |
| 0:18 | Rewind to see the moving region expand, expire and recover. | [Projection and horizon](../src/engine.c) |
| 0:38 | Same delay, different clock bounds. Precision lasts 318 ms versus 11 ms. | [Model](../docs/API.md) |
| 0:50 | A roadside producer stops and restarts while a second object stays tracked. | [Windows bridge](../tools/windows.py) |
| 0:59 | A timing diagram explains expiry while a client is asleep. | [Pulse handler](../src/server.c) |
| 1:12 | Actual QNX 8.0.0 SSH output from a producer-exit test. | [Fault test](../tests/fault.c) |
| 1:18 | Three sensors agree in pairs but have no common position. | [Regression test](../tests/model.c) |
| 1:28 | 1,600 vehicle windows, paired errors and withheld estimates. | [Data and limitations](../docs/VALIDATION.md) |
| 1:45 | Compare four feed repairs on QNX. | [Depot trials](../docs/DEPOT.md) |
| 2:00 | Three scheduling trials on a single virtual CPU. | [Latency workload](../tests/latency.c) |

[Recorded run](evidence/run1.log) · [IPC trace](evidence/demo.jsonl) · [Build configuration](../Makefile)

[Download the demo](https://github.com/couldbeharshith/blind-clock/releases/download/v1.0.0/BlindClock-Demo.mp4) · [Video credits](VIDEO.md) · [Codelab](../docs/CODELAB.md) · [Run guide](../docs/RUN.md)
