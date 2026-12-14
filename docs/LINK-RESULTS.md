# Windows to QNX integration decision

**Flush each report.** In three pairs of native runs, batching four 10 Hz reports missed 180 of 240 next-frame deadlines. Immediate delivery missed zero of 240. Every report met the 100 ms precision requirement at dispatch. A consumer that checks only the validity bit would accept both configurations.

[Protocol written before capture](LINK.md) · [Host timing and independent audit](../tools/link.py) · [QNX v2 client](../examples/link.c) · [Raw timestamps](../submission/evidence/link)

| Run | Reports per flush | Host deadline misses / 80 | Median / max elapsed, ms | Minimum precision left, ms | Final expiry read lag, ms |
|---|---:|---:|---:|---:|---:|
| 1 | 4 | 60 | 106 / 306 | 401 | 15 |
| 2 | 1 | 0 | 4 / 7 | 700 | 15 |
| 3 | 1 | 0 | 4 / 6 | 699 | 14 |
| 4 | 4 | 60 | 106 / 306 | 398 | 15 |
| 5 | 4 | 60 | 105 / 305 | 403 | 16 |
| 6 | 1 | 0 | 4 / 6 | 701 | 16 |

Run `python tools/link.py` offline. Each JSON summary reports nearest-rank p50/p99/max where three values are given. The decision maps batch width to whether all three runs met every requirement. Use `python tools/acceptance.py` for regression against the recorded decision. For a fresh measurement, complete [setup](RUN.md), close the bridge and run from an SDP command prompt with an unused output path.

```bat
python tools/study_build.py
python tools/link.py --guest 192.168.249.71 --folder build/link-01
```

Each run gets a new daemon and a persistent pinned SSH session. Windows schedules reports against a monotonic origin, waits for the last scheduled sample in a batch, probes guest time and flushes the batch. The native client sends PUTs, returning the recomputed decision for each. Host elapsed time includes waiting for the batch, scheduler delay, probing, SSH, IPC and receipt. The delay cost of waiting three frame periods is expected by construction. The experiment measures the residual overhead and whether immediate delivery works on this machine. It does not isolate one-way network latency.

**Audit the clocks.** Each before/after triple is host send, guest timestamp and host receipt in integer monotonic ms. For a triple (a,g,b), guest minus host lies between g−b and g−a under constant offset with ideal timestamps. The adapter uses g−floor((a+b)/2) with half-width ceil((b−a)/2)+2 ms. The 2 ms is assumed slack for drift and quantization. Pre- and post-batch intervals overlapped on all 300 batches. Overlap cannot establish an absolute clock error bound. Probe round trips reached 5 ms. The largest exact-midpoint lifetime gain was 15 ms. This bench points toward removing buffering before improving synchronization.

**Audit a reply.** In [run 1](../submission/evidence/link/run1.json), sequence 1 had an age interval of 300–306 ms, 404 ms left and 11 ms hypothetical synchronization gain. It reached Windows at 304 ms after scheduled capture. The rows store sequence, QNX dispatch, minimum and maximum age, remaining lifetime, synchronization gain, reason bits and host receipt. The independent Python checker reconstructs age, solves the motion budget, verifies ordering and recomputes the final retained disk. The end row holds deadline, READ dispatch, completion, observed mask, disk reasons, x, y and radius. After input stops, a registered wake followed by READ confirms expiry. The listener can have queued periodic pulses. The final disk is outside the map and remains in the object view. No in-map occupancy or autonomous detection claim follows from this test alone.

The payload uses [FHWA NGSIM Peachtree data under CC BY-SA 3.0](VALIDATION.md), translated relative to frame 2525. The same motion repeats six times. The clock exchange, batching, IPC, silence and response times are measured on the Windows and QNX bench. A live roadside sensor, external deployment partner and public-road performance remain untested.
