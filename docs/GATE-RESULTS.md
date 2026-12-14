# Testing a warning limit on simultaneous traffic

**On US 101, 50 more first entries received advance warning at a cost of two extra false ticks. On Lankershim, the same rule failed the alert limit.** Retaining a disk helps diagnose an outage. Whether its warning belongs in a review queue depends on the site.

[Written plan](GATE.md) · [Measured vehicle coordinates](../tools/prepare_gate.py) · [Native replay](../tests/gate.c) · [Independent labels and selection](../tools/gate.py) · [Results and full horizons](../submission/evidence/gate/results.json)

## What transferred

Set a limit of 5% of negative object-time spent warning. Select the longest horizon within that limit on I-80 alone. Retaining expired disks qualified at 900 ms. Dropping expired disks and the velocity baseline qualified at 2,000 ms. We froze these three horizons before evaluating the other two sites. All three use identical delayed observations. Velocity projects a point along the last measured velocity until a 750 ms receipt timeout. Drop applies the engine's per-source lifetime. Retain keeps projecting the disk after that lifetime ends.

| Site and rule | Entries warned / eligible | Lead including misses | False ticks / negative | False time | Episodes | At 2 s ceiling |
|---|---:|---:|---:|---:|---:|---:|
| I-80 retain | 41 / 43 | 1.72 s | 613 / 12,706 | 4.82% | 113 | 17 |
| I-80 drop | 15 / 43 | 0.70 s | 389 / 12,706 | 3.06% | 93 | 15 |
| I-80 velocity | 17 / 43 | 0.77 s | 36 / 12,706 | 0.28% | 14 | 13 |
| US 101 retain | 62 / 62 | 1.77 s | 293 / 11,574 | 2.53% | 99 | 22 |
| US 101 drop | 12 / 62 | 0.39 s | 291 / 11,574 | 2.51% | 89 | 12 |
| US 101 velocity | 27 / 62 | 0.85 s | 30 / 11,574 | 0.26% | 19 | 20 |
| Lankershim retain | 73 / 74 | 1.72 s | 3,780 / 34,435 | **10.98%** | 410 | 21 |
| Lankershim drop | 23 / 74 | 0.62 s | 2,121 / 34,435 | **6.16%** | 384 | 23 |
| Lankershim velocity | 23 / 74 | 0.59 s | 118 / 34,435 | 0.34% | 27 | 15 |

**Decision for these fixtures.** Advance the 900 ms warning filter to further testing on US 101. Reject it for Lankershim under this limit. The point baseline met the limit there and missed 51 of 74 eligible entries. Continue preserving possible occupancy separately from the decision to alert. The limit is a test assumption, with no evidence of a human operator's tolerance.

At two seconds the full retained envelope already warned at the start of every eligible event's lookahead on all three roads. On US 101 it spent 1,385 of 11,574 negative ticks warning, versus 293 after filtering. The longest false episode under the selected retention rule reached the entire two-second observation window at each site. Results at a common ceiling do not imply equal false rates. An alert can precede true entry by more than the selected projection horizon because the uncertain disk touches earlier than the recorded point.

## Read the denominator

* The 3,152 five-second windows contain 115 distinct I-80 IDs, 168 US 101 IDs and 262 Lankershim IDs across 18, 21 and 69 time blocks. They exclude every ID in the earlier fleet fixtures on the corresponding road. All objects in a block share the same time and rigid site transform. Where more than 32 qualify, ascending-ID chunks are evaluated separately. Scoring is per object, with no cross-chunk ranking claim.
* Ticks 10–29 are evaluated. Last receipt is tick 12. At tick t, true contact means at least one raw center inside the fixed gate during t through t+20 inclusive. A false tick is 100 ms of warning without such a point. Episodes are contiguous false ticks per object, truncated at the window boundary. An alert uses the strict test `0 <= entry_ms < horizon`. Zero horizon suppresses all alerts.
* Eligible first entries occur at ticks 30–49. Only warnings in the scored interval and within 20 ticks before entry earn lead. Late entries have fewer scoring opportunities. Missing warnings get zero lead. A miss means no qualifying warning during this outage evaluation, even if a later alert after tick 29 might occur. No vehicle extents, lane labels, human response or collision outcomes are inferred. The same IDs can contribute to multiple windows.
* These are measured trajectories through virtual inspection zones, with a common injected outage. The earlier [translated junction test](STUDIES.md) uses different geometry, clocks and denominators. Its full-horizon retention warning was already active at the scoring ceiling for all 59 first entries. Avoid interpreting that ceiling as reaction time.

## Reproduce

Run `python tools/gate.py` to label and score the archived QNX predictions. To rerun on a [configured guest](RUN.md), use `python tools/study_build.py` and `python tools/gate.py --guest 192.168.249.71 --folder build/gate-01`. The fixed inputs ship as tests/*-gate.csv.gz. Each row stores block number, vehicle ID and 50 local x,y pairs in metres. To regenerate them from the original downloads, run tools/prepare_sites.py and then tools/prepare_gate.py in a scratch checkout. [FHWA NGSIM attribution and CC BY-SA 3.0](TESTBED.md#data-provenance) apply to these extracts, transformed coordinates and derived results. The rounded coordinate axes and retrospective filtering are explicit in the preparation script.

## What did disk growth add?

After reviewing the planned comparison, we removed just the 750 ms timeout from the velocity warning heuristic. This exploratory control keeps the last point moving indefinitely. It provides no precision assurance. [QNX predictions](../submission/evidence/persistent/results.json) and an [independent Python calculation](../tools/persistent.py) agree. The same I-80 selection rule chose 2,000 ms for this control. Run `python tools/gate.py --persistent` or `python tools/persistent.py`.

| Site | Persistent point, warned / eligible | Point false ticks | Point mean lead | Retained disk at selected 900 ms, warned / false ticks |
|---|---:|---:|---:|---:|
| I-80 | 35 / 43 | 93 | 1.52 s | 41 / 613 |
| US 101 | 60 / 62 | 119 | 1.91 s | 62 / 293 |
| Lankershim | 49 / 74 | 259 | 1.22 s | 73 / 3,780 |

On US 101 the large gain over dropping mainly comes from keeping information during silence. Against the persistent point the disk added two warnings and 174 false ticks with lower mean lead. At the same two-second horizon, disk warnings covered all 62 with 1,385 false ticks. On Lankershim, the persistent point met the limit and missed 25 entries. The disk missed one but exceeded the limit. An engineer prioritizing review burden should test the point rule alongside the disk. Keep the expiry flag in either case. The earlier 750 ms baseline and all primary results remain available.
