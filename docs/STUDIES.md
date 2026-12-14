# Acceptance drill for a shuttle integration team

At a blind depot exit, a roadside process can disappear while a separate track keeps arriving. Before connecting an adapter, give the consuming application a test budget. Can it learn that a report has expired within that budget, preserve possible occupancy and keep processing the other track? A stale precise point, a missing warning and a globally unknown map are three different failures to investigate.

**Scope.** This is a lab instrument for trusted QNX clients. Anyone with channel access can publish, change the corridor or retire an expired track. There is no vehicle control, moving ego frame, sensor calibration or field assurance. The inputs below are simulated or replayed. The scheduler, clock, IPC and subscribers are native.

For the uninstrumented v2 process-exit test and input CSV, start with [consumer acceptance](ACCEPTANCE.md). To isolate the peer limit in this instrumented run, use `python tools/studies.py --peer-ms 40`. Observer passes, peer fails.

## Make a decision in two commands

From the repository root with Python 3.11 or later, inspect [the raw capture](../submission/evidence/studies). The second command deliberately fails the tighter budget and returns a nonzero status.

```sh
python tools/studies.py --budget-ms 50
python tools/studies.py --budget-ms 20
```

To measure a fresh guest, follow [Windows setup](RUN.md), close the live bridge, load qnxsdp-env.bat in cmd and choose an unused output directory. Use the address pinned by setup.

```bat
python tools/study_build.py
python tools/studies.py --guest 192.168.249.71 --folder build/studies-01 --budget-ms 50
```

The runner creates an isolated directory under /tmp, leaving deployment and earlier results alone. It refuses to overwrite a host run. Keep raw CSVs and logs alongside the binary hashes. The example budget is an engineering choice for this exercise. Set an application budget before a new trial. A pass describes only those samples.

## When does the consumer actually know?

[The probe](../tests/reaction.c) restores a LiDAR report, then stops sending it until the first registered wake followed by a READ proving that exact sequence expired. It repeats this 120 times per mode. A second thread writes an unrelated peer object over a separate connection, sleeping 20 ms after each completion. The [guest script](../tools/reaction.sh) starts a fresh daemon per mode and verifies the bounded CPU competitor survives the busy trials. [Actual producer death](../tests/fault.c) is tested separately without reads.

The measurement build adds the first expiry dispatch timestamp, source sequence and pulse flag to a private reply on `blindclock.reaction.v1`. The ordinary v2 ABI stays unchanged. The timestamp is sampled at dispatch before evaluation. Deadline equals receipt plus the 150 ms LiDAR silence cap. All times below are **milliseconds since deadline, p50 / p99 / maximum**, nearest rank on the guest monotonic millisecond clock. Wake means return from MsgReceivePulse, and done means return from the fresh READ. Periodic wakes also qualify. A request can discover expiry, including the READ itself, so these are observation times, not causal estimates of event delivery latency.

| One vCPU | Pulse / request | Dispatch | Wake | Done | Peer writes / largest gap |
|---|---:|---:|---:|---:|---:|
| Idle | 68 / 52 | 10 / 19 / 19 | 10 / 19 / 19 | 10 / 19 / 20 | 909 / 27 |
| Busy | 93 / 27 | 4 / 20 / 20 | 9 / 24 / 24 | 14 / 29 / 30 | 688 / 39 |
| Busy, observer 10 → 11 | 91 / 29 | 4 / 19 / 20 | 9 / 28 / 30 | 15 / 33 / 35 | 685 / 49 |

All 360 transitions were observed, zero delivery failures. One peer completion gap exceeded 40 ms in the raised run. A faster isolated READ does not imply a faster fault response. Keep normal priority for this workload until repeated trials justify a change. The producer and reader share a process here. The competing worker and daemon are separate processes. One VM, fixed order and 120 samples per mode cannot establish a worst-case bound.

A [second complete capture](../submission/evidence/studies/repeat) on the same VM produced idle, busy and raised p99 completion lags of 18, 31 and 32 ms. The 20 ms example failed on 60 of 360 reads in this repeat, versus 65 in the first. Run `python tools/studies.py --folder submission/evidence/studies/repeat`. The checker compares deterministic CSVs with the original and checks timing invariants separately. Run `python tests/studies.py` for label reconstruction and negative tests.

## Would we warn about the right object?

[Crossing replay](../tests/crossings.c) translates each consecutive group of four Atlanta displacement windows to starting points (5, −25), (10, −35), (15, −45), (23, −25) m. These are 100 virtual scenes, not simultaneous Atlanta encounters. Peer and roadside streams lag by 300 and 100 ms, with zero injected bias and a ±50 ms bound. During loss they stop at 1.6 s and resume at 3.9 and 4.6 s respectively. Velocity uses the preceding 300 ms. The loss is silence, with contiguous transmitted sequences.

Labels come directly from the recorded points in the 20 × 3.5 m rectangle, independent of predictions. Score first entries from 2.6 through 7.9 s so each has 20 prior opportunities. A miss means no warning in those two seconds. Lead is the mean first warning among detected events. At 74 instants per scene, check current and next 20 points. If none are inside for an object, each warning adds 100 ms of false-warning time. When any object is inside or will enter, the first ranked view must warn and match the earliest sampled contact, ties accepted. Sampling can miss brief contacts.

| Outage policy | Missed / 59 | Mean lead | False object-seconds / 2,793 | Correct first / 1,404 | Degraded ticks / 7,400 |
|---|---:|---:|---:|---:|---:|
| Hold last measured point with 25 cm error | 59 | — | 15.2 | 91 | 7,286 |
| Drop expired hypotheses | 0 | 1.50 s | 229.5 | 735 | 2,846 |
| Retain expired hypotheses | 0 | 2.00 s | 614.7 | 1,138 | 2,846 |

[Raw results including no-loss controls](../submission/evidence/studies/crossings.csv). Hold disables motion and growth even before expiry, so delayed sources often conflict. Drop removes unusable slots from a copy while preserving expected masks. Retain is the shipping engine. Without loss, drop and retain agree on all metrics, including 1,343 correct first choices. During loss, retention gained 403 correct choices at a cost of 385.2 extra false object-seconds. Both caught every eligible first entry. Treat the output as a review queue, never a braking signal. A conservative disk touching the corridor can be a false warning relative to the observed point.

## Does a simpler rule suffice?

[Policy test](../tests/policy.c) uses the [same 45 conditions and alternating vehicle split](VALIDATION.md), with a fixed ±400 ms bound and identical centers. Select the nearest training issuance to BlindClock on Atlanta, breaking ties toward smaller thresholds. Try midpoint age from 0 to 2 s by 10 ms and speed × midpoint age from 0 to 10 m by 5 cm. Freeze the chosen 200 ms and 5 cm on every other site. Each cell is **issued / center errors over 2 m**, on 807,000 opportunities per site and rule. Sets differ. Disk escapes are separate columns in the linked files.

| Held-out windows | Fixed age | Projected travel | BlindClock |
|---|---:|---:|---:|
| [Atlanta](../submission/evidence/studies/policy.csv) | 137,600 / 16,000 | 120,338 / 85 | 113,114 / 106 |
| [I-80](../submission/evidence/studies/i-80.csv) | 137,600 / 14,918 | 763 / 59 | 73,453 / 188 |
| [US 101](../submission/evidence/studies/us-101.csv) | 137,600 / 27,402 | 3,195 / 36 | 54,057 / 27 |
| [Lankershim](../submission/evidence/studies/lankershim.csv) | 137,600 / 23,829 | 71,701 / 116 | 91,646 / 40 |

The speed rule wins on Atlanta by both counts. Its coverage collapses below 0.4% on both freeways. A nearly stationary object can meet a travel cutoff long after a feed dies. Require a separate liveness check. BlindClock also withholds most predictions. These follow-up comparisons reuse known datasets and simulated timing. [FHWA NGSIM attribution and CC BY-SA 3.0 terms](VALIDATION.md) apply to the trajectories and derived results.

## What the engineer should change

* Inspect `sync_gain_ms` before investing in synchronization. For a 5 m/s roadside report with ±400 ms uncertainty, 400 ms nominal age, 25 cm position error, confidence 1 and no motion error, the clock term alone is 2 m. Exact midpoint timing would recover the full 750 ms silence cap at receipt. At zero speed under the same assumptions both lifetimes are 750 ms, so gain is zero. These are counterfactuals.
* [Capacity drill](../tests/churn.c) fills 32 slots. Object 33 is rejected at 600 ms, a stale duplicate cannot revive object 1, confirmed departure frees it at 800 ms and delayed admission clears degradation at 850 ms. The whole map is unknown for 250 of 1,000 ms. Object 2 stays usable. Read its source mask separately.
* Attention order includes freshness and degradation. A roadside entry in 500 ms scores 4,250 and can precede a LiDAR first-bin contact scoring 4,150. Use `entry_ms` directly for time order. Zero means possible overlap during the first 50 ms.
* [ETSI collective perception](https://www.etsi.org/deliver/etsi_ts/103300_103399/103324/02.01.01_60/ts_103324v020101p.pdf) already carries object measurement timing. [Koschi and Althoff’s SPOT](https://doi.org/10.1109/IVS.2017.7995951) established set-based traffic prediction. The contribution here is an inspectable per-source precision deadline with retained occupancy, joint disagreement checks and autonomous enforcement after producer loss on QNX.

## Current build fingerprints

The [latest capture](../submission/evidence/studies/current) repeats all five supplemental programs after the queue analysis was added to the crossing source. The changed assertion line numbers affect the crossing executable fingerprint. Its output and all four policy files reproduce the earlier captures. Use `python tools/studies.py --folder submission/evidence/studies/current` to inspect this run. Its timing samples are separate from the table above.
