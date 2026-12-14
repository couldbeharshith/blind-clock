# Integration contract and model

[Run a real v2 consumer and substitute your adapter data](ACCEPTANCE.md). For geometric ordering include [selection.h](../include/selection.h) and use `bc_earliest(&reply.state)` after a successful call. The pointer expires when the snapshot is reused. A null result means no modeled contact in two seconds. Assess scene degradation separately.

## Boundary

Build clients against [service.h](../include/service.h) and [src/client.c](../src/client.c) with the same QNX SDP 8.0 x86_64 ABI as the server. The service name is `blindclock.v2`. Native structs are local IPC only. Never send their memory representation over a network. A trusted adapter decodes observations, validates sender identity, associates object IDs and converts coordinates and time before calling the service. The demo simulates this boundary. There is no V2X radio stack, network authenticator, time synchronization protocol or tracking by image similarity.

```c
#include "service.h"

int submit(int fd, bc_reply *out)
{
    int64_t now = bc_now();
    if (now < 50) return -1;
    bc_report report = {
        .object=17, .source=ROADSIDE, .expected=(1u<<ROADSIDE)|(1u<<PEER),
        .sequence=1, .capture_ms=now-50, .offset_ms=0, .error_ms=10,
        .x=12, .y=5, .vx=0, .vy=-5, .position_error=.25,
        .velocity_error=.6, .acceleration=4, .confidence=.9
    };
    return bc_call(fd,&report,out);
}
```

Connect once with `bc_connect()` per client thread. A negative descriptor indicates failure. Call `bc_call(fd,NULL,&reply)` to read or provide a report to update and read atomically. Check the return value first. On −1, consult `errno`, discard the entire reply and assume perception unavailable. Even a timeout may leave an applied update. Retry only with the same sequence and payload. On zero check `reply.result` for a submission and `reply.state.degraded` on every response. `bc_disconnect(fd)` closes the connection. See [watch.c](../examples/watch.c).

`TimerTimeout` requests a 500 ms SEND/REPLY timeout. The server’s unblock semantics and scheduling can delay return after receipt. This is no hard upper bound. Clients must independently supervise end-to-end deadlines. The daemon stamps receipt at dispatch and re-evaluates at each request and each received 20 ms timer pulse. The counters are observed pulse deliveries, largest gap between handled pulses including startup, and observed usable-to-expired transitions of the same source sequence during pulse processing. A read that first discovers expiry does not increment the last counter.

## Live notifications and configuration

Version 2 changes the native reply layout. Rebuild all callers. Each of eight listener slots binds a registered event to a QNX connection. Create a private channel, attach a side connection, initialize a pulse, then use `MsgRegisterEvent` with the service descriptor before `bc_subscribe`. The service calls `MsgDeliverEvent` when scene health, track count, source usability, reason bits or corridor dimensions change, plus every fifth timer pulse. Read a fresh snapshot after the pulse and monitor silence independently. See [subscriber](../src/live.c) and [IPC test](../tests/ipc.c).

`notifications` counts successful deliveries to all listeners. `failures` counts errors. A delivery error other than EAGAIN drops the registration. Disconnect frees the slot. An expired sample replaced before observation is excluded. `expirations` counts observed transitions and `idle_expiries` counts those discovered on a timer pulse. `worst_ms` is the largest positive difference between detection and the previous snapshot's projected deadline for that sequence. `late` counts differences over 20 ms. Neither measures browser delay.

`bc_set_corridor(fd,length,half_width,&reply)` accepts lengths 1–28 m and half-widths 0.25–8 m. This global setting is for trusted clients. Inspect each view's `degraded` and the snapshot's `impaired` count to isolate faults. Global quarantine, capacity and empty-scene rules can degrade a scene even with zero impaired tracks.

## Engine

For direct use, zero-initialize one `bc_engine`, serialize all access, and pass non-null pointers to `bc_ingest` and `bc_evaluate`. Times are nondecreasing local monotonic milliseconds, at most 10¹². On invalid evaluation time discard any previous output. The model has no I/O, threads or dynamic allocation. Worst-case loop sizes are 32 tracks × four sources, six pair checks and at most 16 common-point candidates per track, 40 prediction bins and 512 cells per disk, and at most 496 shifts for ranking.

## Input and lifetime

| Input | Meaning and bounds |
|---|---|
| `object`, `sequence` | Nonzero uint32. Sequence increases per object and source. Restart the session before rollover or source epoch reset. |
| `source`, `expected` | Slots 0 LiDAR, 1 camera, 2 peer, 3 roadside. The four-bit mask must include the sending slot and stay fixed per object. One stream per slot per object. |
| `capture_ms` | Sender monotonic epoch in [0, 10¹²]. Never use Unix wall time. |
| `offset_ms`, `error_ms` | Add signed offset bounded by ±10¹² to map capture into local time. Residual absolute error 0–60000 ms must cover drift, rounding and sync error. |
| `x,y` | Metres in one fixed junction frame, each within ±10 km. Positive x follows the corridor and y points left. Transform ego measurements before ingest. |
| `vx,vy` | Velocity vector in m/s, norm ≤100. |
| `position_error` | Initial radial bound 0–100 m. Include registration error and footprint if physical occupancy is needed. |
| `velocity_error`, `acceleration` | Norm bounds 0–50 m/s and 0–30 m/s². Supply physical upper bounds throughout the prediction window. |
| `confidence` | Unitless [0,1] source quality. Changes the allowed imprecision, never shrinks the physical reachable disk. |

The first report establishes the roster. No report at all yields an empty degraded scene. The service cannot infer a never-announced object. An unseen expected slot sets MISSING. Same sequence is DUPLICATE even if bytes differ. A lower sequence or regressing sender capture is REORDERED. Neither refreshes the slot. GAP accepts a jump and increments `skipped` by the number lost. The gap flag lasts until the next consecutive update. ACCEPTED stores a new sample even if already too old to use. FULL rejects object 33 without eviction. INVALID rejects malformed values, future-only intervals, roster changes or invalid time. INVALID ingestion starts a 750 ms global quarantine. FULL records up to 32 distinct rejected IDs. Degradation persists until each rejected ID is admitted after explicit retirement frees capacity. A 33rd unresolved ID latches degradation until restart. Counters remain cumulative. IPC framing failures return errors before ingestion.

Each slot retains its latest accepted report. There is no automatic eviction, tombstone or motion continuity check across replacement. Start a fresh service session to reuse IDs or change coverage. Only a trusted adapter with independent confirmation of departure should call `bc_release(fd, object, &reply)` or `bc_retire(&engine, object, now)`. Check for ACCEPTED. An unknown ID or any remaining usable source prevents retirement. Silence never automatically frees a slot. Drain outstanding messages and never reuse retired IDs in the same session. Retiring removes the disk and leaves lack of evidence unknown. This prototype trusts all local peers.

## Reachability and useful lifetime

For receipt `R`, evaluation `N`, mapped capture `C` and error `E`, the feasible capture interval is `[C−E, min(C+E,R)]`. Reject an empty interval. Subtract the interval endpoints in reverse order from R for latency, or N for age. Latency therefore includes capture processing, transport and queueing through service dispatch. No isolated wire delay is claimed.

Write age in seconds as `[a,b]`. For position p, velocity v, initial error e, velocity error u and acceleration bound A, [project](../src/engine.c) computes

```text
center = p + v (a+b)/2
clock  = |v| (b−a)/2
growth(t) = u t + A t²/2
radius = e + clock + growth(b)
budget = 0.5 + 1.5 confidence        metres
```

The actual capture can shift nominal displacement from its midpoint by at most the clock term. Integrating the acceleration bound gives the quadratic term. The triangle inequality adds those errors even if they align. These assumptions must hold for the guarantee to apply. The implementation uses ordinary double precision, without certified outward rounding.

Let `D = budget − e − clock`. If growth has already consumed D the disk expires. Otherwise the positive deadline in seconds is `2D / (u + sqrt(u² + 2AD))`. This rationalized form avoids subtracting two nearly equal numbers. With u and A both zero there is no growth deadline. Subtract b and take the minimum with the 2 s maximum age and remaining source lifetime since receipt. The latter is 150, 250, 500 or 750 ms in slot order. Round down to whole ms. Zero remaining or confidence below 0.4 means expired. These are illustrative engineering choices requiring calibration.

**Worked example.** For the report above dispatched immediately, age is 40–60 ms. Center y is 4.75 m. Radius is 0.25 + 0.05 + 0.036 + 0.0072 = 0.3432 m against 1.85 m. The dynamic deadline wins over the roadside silence cap. This is a hand calculation, independent of execution.

**Clock diagnostic.** Recompute with both age endpoints at their midpoint, keeping the same motion, confidence, elapsed receipt time and caps. `sync_gain_ms` is the difference in remaining lifetime. It describes a hypothetical exact midpoint timestamp. It cannot increase actual validity and is no promise that resynchronizing will yield that gain.

## Fusion, urgency and output

Each `bc_view` retains the union as separate `disks` indexed by slot and a loose axis-aligned enclosing box. The box can contain gaps. An empty joint intersection sets CONFLICT, including historical hypotheses. Pairwise overlap is insufficient. A common region either contains a disk center or has a boundary vertex where two circles meet. The engine tests these candidates against all disks with a 1e-8 m tolerance after the disjoint-pair check. It preserves the union even when inconsistency is detected. The `observed` mask means ever seen and `usable` means individually within lifetime. A usable source can still conflict. Read the flags and scene status before acting.

The default corridor is x ∈ [0,20], y ∈ [−1.75,1.75] m. For each 50 ms bin over two seconds, `corridor` measures the midpoint center’s distance to the rectangle. It uses the radius at the bin end plus speed × 25 ms to cover continuous motion within the bin. The earliest candidate start is `entry_ms`. Zero covers the first bin. −1 means no candidate within this model and horizon. Expired disks participate to retain potential risk. Coarse bins can cause early warnings.

| Bit | Reason |
|---:|---|
| 1 | MISSING expected source |
| 2 | EXPIRED precision, age, liveness or quality cutoff |
| 4 | CONFLICT no common point |
| 8 | SEQUENCE_GAP in latest update |
| 16 | SILENT receipt deadline reached |
| 32 | CLOCK_LIMIT clock displacement alone consumes remaining initial budget |
| 64 | LOW_CONFIDENCE below quality floor |
| 128 | OVERLAP possible in the first 50 ms |
| 256 | APPROACH possible in a later bin |

Priority adds `4000 − entry_ms` if a candidate exists, 1000 for any degradation bit, and the largest remaining lifetime in ms. Sort descending with stable track allocation order on ties. Scores are policy weights, never probabilities. Any degradation bit on any object makes the entire scene degraded.

Map bit x of row y represents the closed metre square with lower corner `(x−4,y−8)`. A disk touching a cell sets `possible`. In a healthy scene all other cells are `unknown`. Under degradation every cell is unknown, including possible cells. Thus `possible | unknown` is always all ones. Outside the map is unknown. There is no negative evidence model.

## QNX 8.0 references

[Named channels](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_attach.html) · [MsgReceive](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreceive.html) · [Message metadata](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/_msg_info.html) · [Monotonic timers and pulses](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timer_create.html) · [TimerTimeout](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html)

Local names can be impersonated without a deployment policy. This trusted-lab setup does not authenticate process identities or pulse origins. A deployment needs channel access control, process abilities, scheduler/load analysis, time synchronization assurance, independent health monitoring and a safety case.
