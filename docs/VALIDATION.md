# What the QNX tests showed

Run `python tools/acceptance.py` to check the recorded trials offline. [Build and run](RUN.md) explains how to test on a QNX 8.0 guest.

## Does expiry work after a producer exits?

**Yes.** In the [native test](../tests/fault.c), a child submitted one report and exited. The parent slept for 400 ms. A timer pulse expired the report before the next read. The service kept possible occupancy and accepted the next sequence. [Target log](../evidence/run1.log) · [Recorded session](../evidence/live.jsonl) · [Expiry screenshot](../evidence/expired.png)

## Which repair worked?

In the fictional depot exercise, the reader met its 50 ms budget in all four QNX trials. Only the combined feed changes met both remaining requirements, at least 100 ms of useful lifetime and no more than 600 ms between updates.


| QNX capture, with full timeline | Shortest lifetime on arrival | Longest dispatch gap | Worst fresh READ after expiry | Outcome |
|---|---:|---:|---:|---|
| [Original](../evidence/trace/original/verdict.json) | 0 ms | 1,000 ms | 12 ms | Reject both feed checks |
| [Clock only](../evidence/trace/clock-only/verdict.json) | 750 ms | 1,000 ms | 9 ms | Reject continuity |
| [Cadence only](../evidence/trace/cadence-only/verdict.json) | 0 ms | 500 ms | 19 ms | Reject initial precision |
| [Both](../evidence/trace/repaired/verdict.json) | 750 ms | 500 ms | 14 ms | Accept this fixture |

The clock change assumes a tighter error bound. Verify that bound independently before using it with a real device.

## How much did scheduling matter?

The [latency test](../tests/latency.c) measured 2,000 synchronous reads after 100 warm-ups with 128 source slots on one virtual CPU. Raising reader priority reduced the observed 99th percentile under contention.

| p99 in ms | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Single reader, priority 10 | 0.261 | 0.207 | 0.232 |
| Busy, priority 10 | 9.885 | 9.745 | 10.038 |
| Busy, priority 11 | 0.306 | 0.185 | 0.167 |

[Run 1](../evidence/run1.log) · [Run 2](../evidence/run2.log) · [Run 3](../evidence/run3.log) · [Separate kernel trace](../evidence/schedule.log). The longest observed pulse gap was 29 ms. These VM measurements cannot establish a worst-case bound.

## How often was the position wrong?

The [traffic replay](../tests/fleet.c) used 400 ten-second windows at each of four sites. Each window ran under 45 combinations of transport delay, signed clock offset and outage. Timing faults were synthetic. The velocity baseline used a 500 ms apparent-age cutoff.

| Metric | Velocity baseline | BlindClock |
|---|---:|---:|
| Errors over 2 m on 2,206,432 shared predictions | 40,871 | 3,862 |
| Coverage across 6,456,000 opportunities | 58.7% | 34.6% |

BlindClock withheld more estimates. All of the net improvement on shared predictions came from fast clocks. Of 2,233,880 issued disks, 18,370 missed the reference position. Repeated windows are correlated and the assumed motion bounds can fail. [Site results](../evidence/sites.json) · [Comparison data](../evidence/combined.json) · [Timeout analysis](../evidence/audit.json)

## Data credit

U.S. DOT Federal Highway Administration (2016), [NGSIM Vehicle Trajectories and Supporting Data](https://doi.org/10.21949/1504477), via ITS DataHub, accessed 13–14 December 2026. Extracts and derived trajectory data are licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

The lab uses Peachtree vehicle 352, frames 2225–3380, with translated coordinates converted from feet to metres. The fleet excludes that vehicle. The [Peachtree](../tools/prepare_fleet.py) and [other site](../tools/prepare_sites.py) extractors select consecutive 100 ms samples from Peachtree, Lankershim, US 101 and I-80. The crossing animation and depot scenario are simulated.
