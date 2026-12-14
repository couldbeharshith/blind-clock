# BlindClock

**[Try the interactive demo](https://blind-clock.vercel.app/) · [Build on QNX](docs/RUN.md) · [See the results](docs/VALIDATION.md) · [Codelab](docs/CODELAB.md)**

A van hides a cyclist. The roadside sensor goes silent. When should a shuttle stop trusting the last position?

BlindClock runs on **QNX 8.0**. It estimates how long each report stays precise and keeps the region the cyclist could still occupy visible after the report expires.

## See it in 60 seconds

1. Switch between **Clear**, **Delayed** and **Dropout**. At two seconds, the last report is 0.40 m, 1.76 m and 4.01 m off respectively. Toggle **Possible positions** to see what BlindClock retains after expiry.
2. Press play or drag the timeline to watch the signal recover. For a recorded producer failure, open **Film**, choose **Inspect QNX session** and select **Expiry**.

## Verify it on QNX

The [service](src/server.c) receives sensor messages and 20 ms monotonic timer pulses on one QNX channel. Even when the producer exits and the reader sleeps, the service keeps aging reports. The [native test](tests/fault.c) checks expiry, retained occupancy and recovery. See the first six lines of the [QNX run log](evidence/run1.log).

The [build guide](docs/RUN.md) uses QNX SDP 8.0 and `qcc -Vgcc_ntox86_64` on Windows 11 with a QNX 8.0.0 VMware guest. To verify recorded results without the SDK, run `python tools/acceptance.py` with Python 3.11+.

This diagnostic prototype uses simulated sensors and recorded traffic. It does not control a vehicle. [MIT software license](LICENSE) · [Traffic data and attribution](docs/VALIDATION.md#data-credit)
