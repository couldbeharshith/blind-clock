# Which thread needs priority?

**Keep the default priorities for this fixed-release workload.** All four settings passed the [advance criteria](CADENCE.md) on all six blocks. Raising only the writer produced extra timing margin. In this configuration, elevating the observer alone gave little benefit. Priority changes are workload-specific. The [producer-exit test](ACCEPTANCE.md) includes process launch and a relative sleep after each update, which can stretch the feed interval. The fixed-release test removes both effects together.

| Writer / observer | Writer p50 / p99 / max, ms | Observer p50 / max, ms | Lowest competing throughput vs block baseline |
|---|---:|---:|---:|
| 10 / 10 | 7 / 13 / 14 | 16 / 23 | 100% |
| 10 / 11 | 7 / 13 / 15 | 16 / 22 | 97.29% |
| 11 / 10 | 0 / 0 / 5 | 15 / 22 | 97.24% |
| 11 / 11 | 0 / 1 / 3 | 14 / 19 | 98.47% |

Each row covers 900 writer releases and 60 registered expiry observations. Zero means completion within the same clock millisecond. [Native client](../tests/cadence.c) sets and checks thread priorities. The main thread submits ten LiDAR reports 300 ms apart, 40 ms after the start of each cycle. A separate peer writer sleeps until each absolute release on CLOCK_MONOTONIC. The registered observer waits for a pulse and reads until the exact source sequence expires with the original cell still possible. The producer remains alive. Each condition starts an empty ordinary v2 daemon. A priority-10 thread counts groups of 10,000 volatile arithmetic updates until the three-second window ends. This synthetic count measures useful execution opportunity for that loop only.

[Raw samples](../submission/evidence/cadence/samples.csv) are in execution order. Each row stores writer and observer priorities, elapsed load time in ms, loop count, 150 writer completion timestamps and ten deadline/READ completion pairs. Times are relative to trial origin. The [checker](../tools/cadence.py) subtracts scheduled releases, normalizes load rate to the 10/10 run within the same four-condition block and tests the three limits jointly. Each block contains each condition once. Individual timestamps are correlated.

Run `python tools/cadence.py` offline. To reproduce after [setup](RUN.md), stop the bridge and run `python tools/study_build.py`, then `python tools/cadence.py --guest 192.168.249.71 --folder build/cadence-01` from the SDK prompt with your guest address and a new output path.

## Combined workload

[Advance plan](COMBINED.md) · [Twelve native trials](../submission/evidence/combined/samples.csv) · [Run configuration](../submission/evidence/combined/build.json)

Ten independent producers launch before each trial. Each submits once and exits. The reader waits until 215 ms into each 300 ms cycle before processing registered wakes. A peer posts every 20 ms against absolute release times. A priority-10 arithmetic thread measures competing throughput. In six alternating pairs, all 120 exits were reaped before deadline, with the expected cell retained and the peer usable. Both settings qualified. The delayed reader did not impose a need for a priority change on this VM.

| Writer / reader | Worst release to completion | Largest adjacent gap | Largest expiry lag | Minimum relative competing throughput |
|---|---:|---:|---:|---:|
| 10 / 10 | 14 ms | 29 ms | 34 ms | 100% |
| 11 / 10 | 4 ms | 24 ms | 35 ms | 98.36% |

The 10/10 writer met a 20 ms release deadline, yet adjacent completions could be 29 ms apart. The planned gap limit here was 30 ms. Do not infer a 20 ms maximum interval from a 50 Hz schedule. Each data row extends the fixed-cadence format with ten PID, reap time, pulse wake time and peer-sequence groups. Run `python tools/cadence.py --combined`, adding the same guest arguments as above for a fresh collection.

The [fixed-release repeat](../submission/evidence/cadence/repeat) used the updated build that also supports the combined test. All four settings again passed six blocks. Its maximum writer time was 19 ms, largest peer gap 30 ms and largest observer lag 25 ms. This is separate from the original table.
