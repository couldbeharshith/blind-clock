# BlindClock

BlindClock is a QNX 8.0 service that estimates how long a vehicle can use a sensor report. When the sensor goes silent, the service stops reporting a precise position but keeps the region the object could occupy.

[Try the interactive demo](https://blind-clock.vercel.app/) · [Run on QNX](docs/RUN.md) · [Write a subscriber](docs/CODELAB.md)

## Run a first experiment

1. Open the demo and select **Try the junction lab**. Set packet delay and clock ahead to 400 ms each and outage to 800 ms. At two seconds the last reported position is four metres off.
2. Return to the player and choose **Inspect QNX session** to replay a producer outage. To stop and restart a real producer, use the [live testbed](docs/TESTBED.md).
3. Run `python tools/acceptance.py` with Python 3.11+ to verify the captured results. The [depot example](docs/DEPOT.md) explains why a timing fault and a missed update require separate fixes.

## Build and run

The tested target is QNX OS 8.0.0 x86_64 in VMware Workstation with one virtual CPU. The Windows 11 host uses QNX SDP 8.0, `qcc -Vgcc_ntox86_64` (GCC 12.2.0), C11 and Make. Install the [prerequisites](docs/RUN.md) and substitute a free VMnet8 address and your path to vmrun.

```powershell
.\blindclock.cmd 192.168.249.71 --setup --vmrun "F:\Apps\VMware\vmrun.exe" --serve
```

After deployment, double-click [Live-Testbed.cmd](Live-Testbed.cmd) on this Windows host to reopen a stopped bridge while the guest is still running. Other hosts should update the example address first. Open the [live testbed](http://127.0.0.1:8787/live) to start the sensors. The [local lab](http://127.0.0.1:8787/) recomputes both experiments on QNX over SSH. Offline mode uses [captured results](tools/cases.js). For the separate IPC scenario, open [Trace inspector](tools/replay.html) and select [demo.jsonl](evidence/demo.jsonl). Inspect the conflicting locations, clock spike and recovery.

## Architecture

```text
Local LiDAR / camera       Peer vehicle / roadside unit
          \                    /
     Adapter supplies a common frame, IDs and clock bounds
                       |
      bc_report → bc_call() / MsgSend             QNX 8.0
                       |
         blindclockd / MsgReceive ← 20 ms monotonic pulse
                       |
       order checks → disks → validity → corridor sweep
                       |
            ranked snapshot / MsgReply  →  registered pulses → bc-live → SSH → Windows
                /                \
    bc-watch (native)      bc-demo → JSONL → offline viewer
```

The service owns all mutable state. A single receive loop serializes client messages and pulses. A disappearing producer cannot stop the daemon from aging its last report. All model storage is fixed in size. A client can also embed [the model](src/engine.c) directly on QNX.

* **Where could the object be?** Each source gets a reachable disk covering clock ambiguity, initial error, velocity error and bounded acceleration. Conflicting locations stay separate.
* **When does a report expire?** A closed-form solution finds the precision deadline. Source silence, an upper age limit and low confidence can shorten it. The clock diagnostic estimates how much lifetime exact midpoint timing could recover.
* **What needs attention first?** A two-second sweep checks possible corridor entry, including motion between samples. A stable priority queue and bit flags explain the order.
* **What is unknown?** The service returns two 32 × 16 bitmaps. Even if every report expires, potential occupancy survives and the entire field becomes unknown.
* **What happened on the target?** The service counts received pulses, autonomous expirations and maximum observed pulse gap. The offline inspector steps through actual replies. No browser library or web service is required.

## Development

| Need | Read |
|---|---|
| Deployment, dependencies, manual demo | [Run guide](docs/RUN.md) |
| C interface, flags, mathematics and limits | [Integration and model](docs/API.md) |
| Add a native subscriber | [QNX codelab](docs/CODELAB.md) |
| Test design, evidence and failure cases | [Validation](docs/VALIDATION.md) |
| Captured QNX output and replay | [Native log](evidence/run1.log) · [Offline player](tools/film/README.md) |

The prototype uses synthetic observations, recorded windows from 1,601 vehicle tracks across four sites, externally associated IDs and a configurable corridor. It does not control vehicles or establish safety. [MIT](LICENSE) covers the software. The US DOT NGSIM extract and derived trajectory data are [CC BY-SA 3.0](docs/VALIDATION.md#data-credit). Obtain QNX separately.
