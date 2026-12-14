# Diagnose a feed from capture to subscriber

A shuttle integration engineer has a failing feed. Is the camera clock too uncertain, is the producer too quiet, or is the receiving application late? Use the same CSV and the same object, source and sequence across three modes.

| Mode | Command from repository root | What passing establishes |
|---|---|---|
| Saved audit, Python 3.11+ | `python tools/acceptance.py` | The recorded evidence reproduces both expected successes and expected rejections. No guest is contacted. |
| Local model, add host GCC | `python tools/diagnose.py examples/adapter.csv --min-ms 100 --max-gap-ms 600` | Each feed meets the requested lifetime and continuity checks in the supplied timeline. This example should **fail**. |
| Recorded QNX subscriber, add host GCC | `python tools/diagnose.py examples/adapter-repaired.csv --min-ms 100 --max-gap-ms 600 --subscriber-ms 50 --folder submission/evidence/trace/repaired` | The local model passes and an independent QNX process actually observed the required expiries on the saved run. |
| Fresh QNX measurement | Use the command below with your CSV and a new folder. | Same checks on the configured guest with new scheduling and dispatch timestamps. |

## Follow object 17

[Original verdict](../submission/evidence/trace/original/verdict.json) · [Repaired verdict](../submission/evidence/trace/repaired/verdict.json) · [Native observer](../examples/witness.c) · [Join and checks](../tools/witness.py)

* In the original file, roadside sequence 1 arrives with zero precision left. Its hypothetical exact-clock gain is 750 ms. The application sees this failure immediately. Raising application priority cannot recover that lost lifetime.
* Sequence 2 is dispatched at 100 ms and expires at 850 ms. The registered reader wakes and completes at 862 ms. This 12 ms lag meets the 50 ms budget. Sequence 3 does not arrive until 1,100 ms. The gap exceeds the 600 ms continuity limit. Investigate the producer.
* In the repaired fixture the first bound assumes improved synchronization and additional reports bridge the outage. Both terminal reports lose precision after input ends. The independent reader confirms both 14 ms after their deadlines. A customer must substantiate clock bounds separately.

## Test your own data

Use the [header, units and trust boundary](ACCEPTANCE.md#repeat-or-substitute-a-workload). Put private traces under ignored build/. Input is trusted local numeric CSV. After [guest setup](RUN.md), close the bridge. In an SDK prompt with host GCC available run

```bat
python tools/study_build.py
python tools/diagnose.py examples/adapter-repaired.csv --min-ms 100 --max-gap-ms 600 --subscriber-ms 50 --guest 192.168.249.71 --folder build/trace-01
```

The runner copies the trace to a unique directory on the pinned guest, starts an empty v2 daemon and an independent subscriber, then replays the file on the guest's monotonic clock. It removes the named guest trace files on normal completion. Local raw files remain in the selected directory. Interrupted sessions can leave temporary data on the dedicated guest. No public service is involved.

The JSON verdict returns exit 0 for acceptance, 1 for a failed requirement or an inconclusive expiry and 2 for invalid input or execution failure. `--tail-ms` extends only the model-time continuity check. Native collection always allows 1,100 ms of observation after the producer finishes, longer than the longest 750 ms silence cap. The report records the actual PUT dispatch, deadline, registered wake, new READ and completion in milliseconds from the producer origin. The subscriber reconstructs the same receipt timestamp from age and latency. It must see a retained observation, expired source bit and degraded scene. Contacts are hypotheses, not evidence of a physical obstacle.

A replacement at or before expiry needs no stale transition. A report that should expire but has no matching observation is inconclusive. A wake can be periodic, and the READ can discover expiry. The model's gap limit applies to the CSV schedule. For periodic release lateness and actual completion gaps, use [the combined load test](CADENCE-RESULTS.md#combined-workload). The report does not certify physical sensor accuracy or joint agreement. The measured disk escape rate on the four-site replay is [documented separately](VALIDATION.md).

## Read the checks independently

The JSON checks show minimum useful lifetime and maximum gaps. A host-only verdict leaves native checks unchecked. On a guest, both the supplied schedule and consecutive dispatch gaps must meet the feed limit. An expired interval before replacement fails continuity even when the subscriber reported it promptly. If only dispatch gaps fail, inspect scheduling and transport before changing clock bounds. If only subscriber lag fails, inspect reader scheduling and queued work. A single report cannot measure a consecutive gap.

The capture index hashes normalized input, binary manifest, build metadata and the three native logs. The verifier also reconstructs the disk radius from the raw motion fields at the subscriber READ. The bundled indices were added after capture. Hashes detect local drift and cannot prove authenticity. Never rely on a regenerated index to establish that an edited trace ran on QNX.

A single report has zero consecutive pairs. The scheduled and native gap checks show unchecked and a null maximum in that case. Final silence is measured from the last arrival of each stream through the end of the input plus the requested tail. The first-source delay starts when its object first appears. An expected source that never arrives or first appears after the gap budget fails. A reported residual is the remaining precision deficit in milliseconds even with exact midpoint timing.
