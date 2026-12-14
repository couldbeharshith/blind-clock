# Depot 17 · Which fix should ship to the integration bench?

**Fictional customer brief, actual QNX 8.0 measurements.** The customer, sensors and budgets are illustrative. These are not partner results. This retrospective exercise uses two existing captures and two new single-change trials. No field validation or hardware adoption is claimed.

A shuttle depot receives crossing reports for object 17 and a stationary reference, object 23. During a dry run, the display loses precision. The camera team proposes tighter time synchronization. The gateway team proposes more frequent transmissions. The application team suggests raising reader priority. The test lead wants to know which change to trial first.

## Decision

**Advance both feed fixes together. Leave reader priority alone for this workload.** The reader met its 50 ms expiry budget in every run. The first moving report initially had no useful lifetime. Correcting the assumed clock bound restored its precision but left a 1,000 ms hole between updates. Correcting only the cadence left that first report unusable.

| QNX capture, with full timeline | Shortest lifetime on arrival | Longest dispatch gap | Worst fresh READ after expiry | Outcome |
|---|---:|---:|---:|---|
| [Original](../submission/evidence/trace/original/verdict.json) | 0 ms | 1,000 ms | 12 ms | Reject both feed checks |
| [Clock only](../submission/evidence/trace/clock-only/verdict.json) | 750 ms | 1,000 ms | 9 ms | Reject continuity |
| [Cadence only](../submission/evidence/trace/cadence-only/verdict.json) | 0 ms | 500 ms | 19 ms | Reject initial precision |
| [Both](../submission/evidence/trace/repaired/verdict.json) | 750 ms | 500 ms | 14 ms | Accept this fixture |

The clock change assumes ±25 ms instead of ±400 ms on object 17’s first report. Never narrow a real clock bound without independent measurement. The cadence change adds updates for both objects at 600 ms, renumbering later sequences. At least 100 ms lifetime represents one nominal 10 Hz processing cycle. The 600 ms maximum interarrival interval leaves 150 ms before the roadside silence cap. A 50 ms subscriber allowance represents one 20 Hz diagnostic refresh. Check both scheduled and actual intervals. Any unobserved required expiry is inconclusive.

## Reproduce the decision

Run `python tools/acceptance.py` to verify the saved timelines. With host GCC, reproduce a single verdict below. It should exit 1. Change both occurrences of clock-only to cadence-only to see the other failure.

```sh
python tools/diagnose.py examples/clock-only.csv --min-ms 100 --max-gap-ms 600 --subscriber-ms 50 --folder submission/evidence/trace/clock-only
```

[Run your own file on QNX](DIAGNOSE.md). A daemon, producer and separate registered subscriber run on one virtual CPU. The subscriber observes a retained disk through a fresh READ. A queued pulse is not proof of current state. Each row above is a single short replay, so differences of a few milliseconds cannot rank scheduling performance. For that question see the [combined workload](CADENCE-RESULTS.md#combined-workload).

This decision is about integration diagnostics. Real position errors can escape the assumed disk. A failed timing check warrants investigation and a passed check cannot authorize vehicle motion.
