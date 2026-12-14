# Experimental record · 14 December 2026

[Supplemental native trials](STUDIES.md) cover deadline-to-READ timing, multi-object warning outcomes, capacity recovery and a speed-aware comparator. The primary velocity comparison below is sensitive to the injected timing distribution. All 37,009 net fewer paired errors arise on fast clocks, 29,630 at +400 ms. At zero skew 12,187 of 782,400 issued disks still miss the recorded point. With no receipt clipping the midpoint center equals apparent-age velocity. Motion bounds and finite-difference velocity remain sources of error even with perfect clocks.

Windows 11, Ryzen 7 7840HS, VMware Workstation, one vCPU, 1 GiB, QNX 8.0.0 x86_64, qcc GCC 12.2.0. Three sequential runs on one boot. Each scenario gets a new daemon. Host load and CPU placement were uncontrolled. The raw logs combine stdout then stderr. Terminated lines reflect intentional process teardown.

[Trial 1](../submission/evidence/run1.log) · [Trial 2](../submission/evidence/run2.log) · [Trial 3](../submission/evidence/run3.log) · [SHA-256](../submission/evidence/sha256.txt) · [Trace](../submission/evidence/demo.jsonl) · [Reproduce](RUN.md)

## Can scheduling change the tail?

[bc-latency](../tests/latency.c) fills 32 tracks with four sources each, discards 100 warm-ups and measures 2,000 synchronous READ round trips using CLOCK_MONOTONIC. Nearest-rank percentiles include evaluation, copies and IPC. The busy cases add the same bounded arithmetic worker at default priority. Only the reader requests a one-level priority increase via sched_setparam. The runner checks that the worker process remains present. Run order is fixed. Slower trials cross more expiration boundaries. The daemon still evaluates all slots.

| p99 in ms | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Single reader, priority 10 | 0.261 | 0.207 | 0.232 |
| Busy, priority 10 | 9.885 | 9.745 | 10.038 |
| Busy, priority 11 | 0.306 | 0.185 | 0.167 |

All 18,000 measured calls completed below 20 ms. Maximum observed latency was 10.830 ms. Maximum observed pulse gap reached 29 ms against a nominal 20 ms interval. This experiment measures the overall scheduling effect. It does not isolate priority inheritance, quantify fairness to other processes or establish worst-case latency.

### Kernel scheduling evidence

The [two additional instrumented trials](../submission/evidence/schedule.log) used tracelogger. Within the filtered capture the daemon had 256 THRUNNING records at priority 10 in the baseline. With the reader raised it had 618 at priority 11 and 71 at 10. The worker remained at 10. Counts describe the trace window only. They cannot quantify CPU share or assign the timing improvement to a single kernel mechanism. The untraced trials above exclude logger overhead.

[Priority counts](../submission/evidence/running.json) · [Equal priority CSV.gz](../submission/evidence/normal.csv.gz) · [Raised reader CSV.gz](../submission/evidence/priority.csv.gz) · [Capture procedure](TESTBED.md)

## Can it detect disappearance without polling?

[bc-fault](../tests/fault.c) spawns a child that submits one LiDAR report and exits without closing its connection explicitly. The parent waits 400 ms without reading. Only the pulse branch can increment the idle-expiry counter. The test requires a new idle expiry, retained possible occupancy, unknown coverage and recovery on sequence two. [IPC tests](../tests/ipc.c) also check malformed messages, duplicate rejection and retirement. [Model tests](../tests/model.c) include three radius-one disks separated by 1.9 m. Every pair overlaps but the circumradius exceeds one metre. They must disagree.

Every recorded demo passed the [19-event checker](../tools/check.py). Browser tests cover desktop and mobile widths, playback, controls and results loaded from a live guest and local files.

In the [recorded live drill](../submission/evidence/live.jsonl) three successive sensor stops and restarts preserved the daemon PID. The last sample shows 730 timer pulses, 168 subscriber wake-ups, zero failed deliveries and three observed expirations. Worst observed expiry lag was 18 ms. This is a short functional test. A busy or suspended host can delay both pulses and notifications.

## Does the projection help?

[bc-lab](../src/lab.c) embeds the same C engine on QNX. Event time advances deterministically. This isolates prediction quality from VM scheduling. A synthetic cyclist brakes at 3 m/s² for one second. All 27 cases contained every synthetic reference position. The recorded experiment is separate.

[Peachtree data](../tests/peachtree.csv) contains one vehicle, 1,156 consecutive frames. Global coordinates are translated and converted from feet to metres. A simulated producer estimates velocity by backward difference over 300 ms. Only delayed samples reach the receiver. For each combination of 100/400/800 ms transport delay, 0/100/400 ms fast clock and 0/800/1,600 ms link outage, we suppress arrivals starting at 1.6 s in each 5 s cycle. These 31,014 evaluations reuse one trajectory. They are correlated and do not represent 31,014 independent drives.

All methods see the same reports. Hold-last always predicts. Constant velocity uses apparent age clipped at zero and abstains above 500 ms. BlindClock assumes symmetric clock bounds equal to the injected skew magnitude, 0.25 m initial error, 1 m/s velocity error, 4 m/s² acceleration bound and 2 m precision budget. A prediction is counted if the source remains individually usable. Scene flags still apply. Error is Euclidean distance from the recorded reference point. The 2 m cutoff is an experimental choice.

With 400 ms delay, 400 ms skew and 800 ms outage, velocity issued 1,080 predictions and BlindClock issued 676 of 1,149. On the 676 shared frames, velocity exceeded 2 m on 12 and BlindClock on one. Six reference positions fell outside the disk across all 1,149 frames. With 100 ms skew both predictors had zero large errors on 980 shared frames. Across the matrix up to 28 points escaped in a single run. Sensor noise, motion and finite-difference errors can exceed assumed bounds. This is a diagnostic study, not a validated safety envelope.

## Four-site replication

[All methods](../submission/evidence/combined.json) · [Site results](../submission/evidence/sites.json) · [Replication runner](../tools/sites.py)

The same QNX binary processed 400 windows at each of four sites. The runner checked the guest executable against its SHA-256 in the build manifest before the three additional runs. Each site contributed 1,614,000 prediction opportunities across the 45 timing conditions described below. The recorded traffic supplies reference positions. Packet timing and sensor faults are synthetic.

| Site | Shared with velocity | Velocity errors >2 m | BlindClock errors >2 m | BlindClock issued | Issued disks missing the reference |
|---|---:|---:|---:|---:|---:|
| Peachtree | 594,113 | 6,441 | 1,162 | 601,675 | 5,980 |
| Lankershim | 537,712 | 8,487 | 656 | 544,708 | 5,771 |
| US 101 | 503,127 | 6,763 | 269 | 509,569 | 1,064 |
| I-80 | 571,480 | 19,180 | 1,775 | 577,928 | 5,555 |
| Total | 2,206,432 | 40,871 | 3,862 | 2,233,880 | 18,370 |

The acceleration baseline had 41,337 large errors on the same shared frames. Across all 6,456,000 opportunities, velocity and acceleration each issued 58.7% of the time and BlindClock 34.6%. On BlindClock's full set of 2,233,880 issued predictions, the diagnostic with true age beat BlindClock by 3,455 versus 4,324 large errors. This identifies clock quality as a practical intervention. Site differences and correlated windows preclude a field performance guarantee.

### Atlanta detail

[QNX benchmark](../tests/fleet.c) · [45 conditions × 5 predictors](../submission/evidence/fleet.csv) · [Data selection](TESTBED.md#data-provenance)

For each of 400 other vehicle windows we injected delays of 100, 400 or 800 ms, signed clock offsets of −400, −100, 0, +100 or +400 ms and outages of 0, 800 or 1,600 ms. The replay starts after six history frames and transport delay. Position deltas over 300 ms give velocity. The acceleration baseline uses two such successive intervals with the acceleration vector limited to 4 m/s². Both conventional baselines use a 500 ms apparent-age cutoff. The exact-time diagnostic gets true packet age and has an information advantage.

| Method | Issued out of 1,614,000 | Errors over 2 m among issued | Shared with BlindClock | Errors on shared frames, method / BlindClock |
|---|---:|---:|---:|---:|
| Hold last | 1,614,000 | 828,110 | 601,675 | 110,915 / 1,326 |
| Velocity | 947,600 | 196,282 | 594,113 | 6,441 / 1,162 |
| Acceleration | 947,600 | 196,885 | 594,113 | 6,650 / 1,162 |
| Velocity with exact age | 1,614,000 | 65,250 | 601,675 | 964 / 1,326 |
| BlindClock | 601,675 | 1,326 | 601,675 | 1,326 / 1,326 |

**Where the gain comes from.** Positive clock offsets explain all the aggregate paired improvement against conventional velocity. At +400 ms the counts were 5,348 versus 217. At zero they tied at 354. At −400 ms there were no shared predictions. The method clips the latest possible capture at receipt. This matters when the nominal timestamp looks too recent. A baseline with true age beats BlindClock on shared predictions. Column names bc_wins, bc_losses and comparable count vehicle-condition pairs against velocity only. These diagnostics and disk-escape counts repeat across methods, so aggregate each once per condition.

**Where it fails.** BlindClock withheld 1,012,325 estimates. In 5,980 of its 601,675 issued estimates the reference point was outside the predicted disk. Across expired and current disks the count was 15,361. A reference point can escape a small disk even when the center error is below two metres. Real measurement noise and finite-difference errors can violate the assumed input bounds. None of these figures measure crash avoidance.

## Could a fixed timeout do the same job?

[Vehicle-level outcomes](../submission/evidence/audit.csv.gz) · [Cutoff curves](../submission/evidence/audit.json) · [Analysis](../tools/film/audit.py)

Both rules use the identical projected center, including the same clock bound and receipt constraint. The fixed rule issues if midpoint age is at most its cutoff. BlindClock uses the full validity policy, including source silence, age and motion limits. We compared 41 cutoffs from 0 through 2,000 ms in 50 ms increments on alternating sorted vehicle IDs, choosing the closest coverage to BlindClock on the first 200. The other 200 supply the results below. This split holds out vehicles for cutoff selection only. It is a follow-up analysis of the same Atlanta dataset, with no external validation.

| Clock bound | Rule | Issued / 807,000 | Errors over 2 m | Error rate among issued |
|---|---|---:|---:|---:|
| Offset magnitude | Fixed 350 ms | 281,600 | 16,894 | 6.00% |
| Offset magnitude | BlindClock | 302,280 | 611 | 0.20% |
| Constant ±400 ms | Fixed 200 ms | 137,600 | 16,000 | 11.63% |
| Constant ±400 ms | BlindClock | 113,114 | 106 | 0.094% |

With the constant bound, BlindClock gets no per-case knowledge of the injected skew magnitude. Coverage is 14.02% versus 17.05% for the fixed rule. The discrete thresholds leave a coverage gap. This comparison measures the choices each policy makes, using different sets of frames. It does not compare the same predictions twice. The lab exposes every cutoff, including more conservative settings.

The 95% percentile intervals for fixed minus BlindClock error rate are 4.978–6.601 and 9.930–13.119 percentage points respectively. We resampled 200 whole test vehicles with replacement 2,000 times, keeping the two methods paired, all repeated conditions together and the chosen cutoff fixed. Shared road conditions and site selection remain uncontrolled. These intervals describe variation within this sample only.

### Do the Atlanta cutoffs transfer?

We froze the 200 ms choice for the constant ±400 ms bound before the additional runs. No site-specific tuning. For each row the fixed rule issued 275,200 out of 1,614,000 predictions. The table counts errors over two metres among each policy's own issued frames.

| Additional site | Fixed errors | BlindClock errors | BlindClock issued | BlindClock coverage |
|---|---:|---:|---:|---:|
| Lankershim | 47,061 | 69 | 177,267 | 11.0% |
| US 101 | 57,125 | 31 | 108,067 | 6.7% |
| I-80 | 28,626 | 381 | 144,649 | 9.0% |

BlindClock loses most availability in this stress case. The low issued error rate cannot justify relying on a remote sensor alone. The 350 ms offset-magnitude comparison and all alternative thresholds are in the per-site files. In audit.csv.gz, bound −1 denotes the injected offset magnitude and cutoff −1 selects BlindClock. The four integers in each policy result in sites.json are opportunities, issued estimates, errors over two metres and escaped disks.

## Data credit

U.S. Department of Transportation Federal Highway Administration (2016). [Next Generation Simulation (NGSIM) Vehicle Trajectories and Supporting Data](https://doi.org/10.21949/1504477). Provided by ITS DataHub through Data.transportation.gov, accessed 2026-12-13. [Source query](https://data.transportation.gov/resource/8ect-6jqj.csv?$select=frame_id,global_x,global_y&$where=vehicle_id=352%20and%20location=%27peachtree%27&$order=frame_id&$limit=2000). Selected frames 2225–3380, removed header and quotes. The CSV, [fleet extract](../tests/fleet.csv) and derived Peachtree data in cases.js, study.js and the evidence files are provided under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The additional [site extracts](TESTBED.md#data-provenance) and their derivatives use the same attribution and license. Original software is MIT licensed.
