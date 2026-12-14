# Decide whether a consumer tolerates producer loss

**First run** from the checkout, with Python 3.11 or newer. These commands audit ordinary QNX 8.0 v2 replies saved by the [loss client](../tests/loss.c). No SDK or dependencies are needed for this check.

```sh
python tools/loss.py --budget-ms 50 --peer-ms 40
python tools/loss.py --budget-ms 50 --peer-ms 20
```

For CI, append `--report build/check-01.json` to either command. Use a new filename. The JSON verdict includes both limits, run fingerprint, failed groups, and every offending sequence, time interval and overrun. Rejected evidence produces no verdict.

The first command passes 144 exits. The second returns failure on the competing writer. A team refreshing a diagnostic console at 20 Hz might allow one display interval after expiry and two periods of a nominal 50 Hz feed between peer completions. Requiring one peer period changes the decision. **Do not accept this loaded configuration for a 20 ms peer limit** even though every subscriber read meets 50 ms. These are illustrative engineering budgets chosen after exploratory testing. Specify yours before a new run. There is no vehicle safety claim.

## Test a custom file

With Python 3.11+ and GCC on PATH, compare the same two source limits on two trusted [input files](../examples/adapter.csv). The program compiles the actual engine into a temporary directory and prints JSON. It sends no data to a guest.

```sh
python tools/diagnose.py examples/adapter.csv --min-ms 100 --max-gap-ms 600
python tools/diagnose.py examples/adapter-repaired.csv --min-ms 100 --max-gap-ms 600
```

The first exits 1. Object 17 sequence 1 has zero lifetime and 750 ms hypothetical clock gain. Object 23 later has an 800 ms arrival gap and object 17 has a 1,000 ms gap. The [corrected fixture](../examples/adapter-repaired.csv) assumes a tighter initial timing bound and adds both missing 600 ms updates. It exits 0. Establish a real bound independently before using it. Exit 2 means rejected input or missing tooling. Substitute your own path using the header and units below.

The limits apply to each ID and source from its first arrival to the final input time. Add `--tail-ms 800` to include 800 ms of end silence. The verdict records the first observed violation and all other breaches, including sequence gaps and permanently absent expected slots. Arrival intervals are checked at replacement or trace end. A replacement at the old deadline bridges the interval. An expired final sample at the observation endpoint fails. The receipt clock here is model time. Native subscriber delay is unavailable and reported as null. Passing says nothing about joint consistency, capacity outside the file or operator response. Use the native tests separately.

## Test a remedy before changing configuration

For the 50 ms observer and 20 ms peer limits above, repeat the busy 32-track case with the entire loss client launched at priority 10 or 11. The competing worker and daemon launch commands stay fixed. Each pair runs both configurations, reversing order on alternate pairs. This changes the observer, its writer thread and spawned producer context together. The earlier [observer-only probe](STUDIES.md) measured a different workload and showed no similar benefit.

| Client launch | Failed batches | Peer gaps over 20 ms | Largest gap | Expiry reads over 50 ms | Largest lag |
|---|---:|---:|---:|---:|---:|
| on -p 10 | 6 / 6 | 258 / 2,189 | 30 ms | 0 / 72 | 29 ms |
| on -p 11 | 0 / 6 | 0 / 2,039 | 10 ms | 0 / 72 | 5 ms |

The whole-batch totals include child launch and warmup. Summed first-to-last peer intervals were 44.496 s for priority 10 and 12.353 s for priority 11. An exploratory check counts only gaps with both completions between confirmed exit and completed READ for the same producer. At priority 10, 45 of 415 such gaps exceeded 20 ms, distributed 10, 6, 5, 7, 7 and 10 across batches. At priority 11, zero of 1,782 exceeded it. Faster writes fit more samples inside each window. The six pairs provide a more useful replication count than the correlated gaps.

For this producer-exit workload, advance priority 11 to the next integration test. Measure impacts on other applications before deploying. This peer loop sleeps 5 ms after work. The gap limit tests continuity rather than periodic release jitter. Both launch settings use the same executable. The experiment cannot isolate priority inheritance or establish a hard deadline. [Separate fixed-release trials](CADENCE-RESULTS.md) varied writer and observer independently and tracked competing work.

```sh
python tools/loss.py --paired --budget-ms 50 --peer-ms 20
```

Expect a nonzero exit naming only p10/32. Inspect the reported worst sequence pairs and monotonic intervals in the [paired files](../submission/evidence/loss/paired). Add `--paired` to a fresh guest run below to reproduce both configurations. Each [run index](../submission/evidence/loss/run.json) binds normalized raw files and measured source contents to a SHA-256 ID. These local checks detect drift, not forgery. The indices for saved runs were computed after collection. Run `python tests/acceptance.py` to exercise missing, swapped, truncated and temporally impossible logs.

## What changed on the guest

[Raw trial files and binary fingerprints](../submission/evidence/loss) · [Checker](../tools/loss.py) · [Guest script](../tools/loss.sh)

| One vCPU | Tracks | Distinct exits | Deadline to completed READ, ms p50 / max | Peer completions, gap count | Gap p50 / max, ms | Gaps over 20 ms |
|---|---:|---:|---:|---:|---:|---:|
| No competitor | 2 | 36 | 2 / 9 | 936 | 6 / 11 | 0 |
| No competitor | 32 | 36 | 3 / 6 | 1,020 | 6 / 11 | 0 |
| Competing CPU worker | 2 | 36 | 16 / 23 | 1,370 | 15 / 24 | 2 |
| Competing CPU worker | 32 | 36 | 13 / 19 | 1,097 | 20 / 29 | 115 |

[A second end-to-end run](../submission/evidence/loss/repeat) used the same order. The worst subscriber lag was 27 ms and the largest peer gap was 30 ms. Check with `python tools/loss.py --folder submission/evidence/loss/repeat`.

Each of twelve shuffled batches (seed 7461) starts a fresh ordinary daemon. Each producer sends one LiDAR PUT for object 1, verifies 150 ms remaining, then exits without disconnecting. The subscriber waits for successful child exit before deadline, receives a registered pulse and reads until the exact sequence is silent. Periodic pulses qualify. A READ can discover expiry. The [separate no-read test](../tests/fault.c) proves pulse-only expiry, and the [instrumented experiment](STUDIES.md) isolates dispatch lag. These measurements cover different questions.

The subscriber reconstructs receipt as snapshot time minus minimum age plus minimum receipt latency. It adds the LiDAR silence cap. All timestamps are guest monotonic milliseconds. Reaped time is an upper bound on process exit. Each row must show a different PID, a later peer sequence, usable mask 8 on object 2, one impaired track, exactly bit 13 in possible row 8 for (9.5, 0.5), all bits unknown there, and zero event delivery failures. Each next producer must restore precision before exiting. A hung or rejected trial aborts the batch.

A separate thread writes object 2 on its own connection, optionally updates one of 30 other roadside objects in rotation, then sleeps 5 ms. The 32-track case fills all object slots with one source each. Its writer loop does more work. Avoid attributing differences solely to table size. Gap counts use consecutive completed object 2 PUTs within a batch, excluding start and teardown. At 36 reads per condition nearest-rank p99 equals the maximum. These samples share one VM and capture no hardware sensor delays.

## Repeat or substitute a workload

After [guest setup](RUN.md), close the bridge. From an SDK command prompt in the checkout use a fresh output path and the pinned guest address. The script checks for an unused service name. It keeps the raw files even if your timing budget fails.

```bat
python tools/study_build.py
python tools/loss.py --guest 192.168.249.71 --folder build/loss-01 --budget-ms 50 --peer-ms 40
```

To investigate sensor timing independently, copy [adapter.csv](../examples/adapter.csv) and replace the rows with your own trusted observations. [The adapter](../examples/adapter.c) accepts the same CSV on the host and QNX. Host mode replays the engine with virtual time. QNX mode schedules real PUTs at absolute monotonic times through the production client. In a host shell with GCC use

```sh
mkdir -p build
gcc -std=c11 -Wall -Wextra -O2 -Iinclude examples/adapter.c src/engine.c -o build/adapter -lm
build/adapter < examples/adapter.csv
```

For QNX copy build/bc-adapter, build/blindclockd and examples/adapter.csv with the [pinned SCP procedure](CODELAB.md) to an isolated directory, make both binaries executable, then run there on an unused service name.

```sh
./blindclockd & pid=$!
sleep 1
./bc-adapter < adapter.csv
kill "$pid"
```

Use the exact header, decimal numeric fields, one report per line under 512 bytes, no quotes. Supply sorted relative arrival times `at` in milliseconds from 0 to 3,600,000. The adapter computes nominal capture from scheduled arrival minus signed apparent age (`age`, ±60,000 ms). Include the offset correction in that age. Supply the symmetric clock bound in ms, source slot 0–3, expected bit mask and increasing sequence per ID and slot. Use metres, seconds and the [API bounds](API.md) for all motion inputs. The first rejected report stops replay, earlier PUTs remain applied. Always restart with an empty daemon. Keep real traces private.

To follow object 17 on every input after first sighting, use `./bc-adapter 17 < adapter.csv` on a fresh daemon. The [native watch trace](../submission/evidence/loss/adapter-watch.csv) shows slot 3 reason mask 34 at startup (clock limit and expired). At 1,000 ms the last sequence is still 2 with mask 18 (silent and expired). At 1,100 ms sequence 3 has usable mask 8 and zero reasons. Entry −1 means no projected contact. The two row-8 words are scene maps. Add an end-of-input read with `./bc-adapter 17 800 < adapter.csv`. The last argument adds 800 ms of silence after the last PUT. [The recorded result](../submission/evidence/fanout/tail.csv) includes separate disk reasons, view reasons (including conflict and missing sources) and scene degradation. A requested ID never seen exits with status 2. The custom adapter replay is separate from the fixed producer-exit workload.

Compare scheduled and actual dispatch in the [native fixture output](../submission/evidence/loss/adapter-out.csv). In the fixture, 17 initially has zero lifetime and 750 ms hypothetical gain, while stationary 23 has 750 ms lifetime and no gain. Reducing the moving source's bound from 400 to 25 ms restores precision. The 1,000 ms row shows 23 usable while 17 has silently expired. At 1,100 ms the feed recovers. The fixture is synthetic. Hardware adoption, clock-bound calibration and field performance are unverified.

## Choose what goes first

Use [bc_earliest](../include/selection.h) for the first possible geometric contact, with lower ID breaking ties. It returns a borrowed view or null. The original snapshot order prioritizes diagnostic attention including degraded feeds. A missing contact never establishes free space.

[Same hypotheses, two rankings](../submission/evidence/loss/queue.csv) on the [virtual junction replay](STUDIES.md). During loss, retained occupancy produced 332 distinct false episodes lasting up to 7.4 seconds versus 203 lasting up to 4.1 seconds for dropping expired slots. An episode is a continuous run of false-warning ticks for one object within a scene. Among 1,404 positive instants, selecting earliest contact instead of attention improved correct first choices from 1,138 to 1,164 for retention and from 735 to 741 for dropping. With retention, adjacent nonempty top-ID switches fell from 122 to 86. Use geometric ordering for a crossing review list and show source degradation separately. This comparison is exploratory. The [FHWA NGSIM attribution and CC BY-SA 3.0 terms](VALIDATION.md) apply to derived queue data.

## Full table and subscriber saturation

[Fan-out test](../tests/fanout.c) · [Native output](../submission/evidence/fanout/fanout.log) · [Build hashes](../submission/evidence/fanout/sha256.txt)

With the live bridge closed, copy build/bc-fanout and build/blindclockd from `python tools/study_build.py` into an isolated guest directory as above. Start an empty daemon, run `./bc-fanout`, then stop the daemon. Two batches of eight independent registered processes each read all 32 objects with all four slots observed. A ninth subscription returned ENOSPC in each batch. The daemon remained running as all eight disconnected and eight replacements registered. The writer continued updating all slots after changing corridor length from 20 m to 9 m. Reader 7 slept 350 ms before receiving, then issued a fresh READ. It saw minimum sequences 8 and 18 versus 2 and 11 for the prompt readers. Both batches delivered 12 events with zero daemon delivery failures. Elapsed time includes the startup barrier. This tests recovery with queued pulses and slot reuse, not guaranteed delivery of every transient change. It ran separately from the exit and scheduling comparisons.
