"""Check a captured bc-demo trace. Never synthesize target evidence."""

import json
import math
import sys
from pathlib import Path


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def verify(frames):
    events = [
        ("Blind junction", "read"),
        ("Roadside detects crossing", "accepted"),
        ("Repeated packet", "duplicate"),
        ("Peer corroborates", "accepted"),
        ("Late sequence", "reordered"),
        ("Conflicting location", "gap"),
        ("Clock uncertainty spikes", "accepted"),
        *[("Link fading", "read")] * 6,
        ("Radio silence", "read"),
        ("Stale on arrival", "accepted"),
        ("Roadside recovers", "accepted"),
        ("Fresh agreement", "accepted"),
        ("Local track enters queue", "accepted"),
        ("All streams silent", "read"),
    ]
    require(
        [(f["event"], f["result"]) for f in frames] == events, "unexpected script or RPC result"
    )
    require(not frames[0]["tracks"] and frames[0]["degraded"], "expected empty start")
    for i, f in enumerate(frames):
        if i:
            for key in ("time", "pulses", "expiredIdle", "gap", "skipped"):
                require(f[key] >= frames[i - 1][key], f"regressed {key} at {i}")
        require(len(f["possible"]) == len(f["unknown"]) == 16, "map shape")
        for p, u in zip(f["possible"], f["unknown"]):
            require(
                p | u == 0xFFFFFFFF and (not f["degraded"] or u == 0xFFFFFFFF),
                f"unsafe map at {i}",
            )
        priorities = [t["priority"] for t in f["tracks"]]
        require(priorities == sorted(priorities, reverse=True), "queue order")
        for t in f["tracks"]:
            observed = usable = 0
            for d in t["disks"]:
                bit = 1 << ["LiDAR", "Camera", "Peer", "Roadside"].index(d["source"])
                require(not observed & bit, "duplicate source")
                observed |= bit
                if d["left"] > 0:
                    usable |= bit
                require(math.isfinite(d["r"]) and d["r"] >= 0, "radius")
                require(0 <= d["age"][0] <= d["age"][1], "age interval")
                require(bool(d["flags"] & 2) == (d["left"] == 0), "expiry mismatch")
            require(
                usable == t["usable"] and observed and not observed & ~t["expected"],
                "inconsistent source masks",
            )
            require(bool(t["flags"] & 1) == (observed != t["expected"]), "missing flag")
            require(bool(t["flags"] & 2) == (observed != usable), "expired flag")
    main = [f["tracks"][0] for f in frames[1:]]
    require(main[0]["flags"] & 1, "expected missing peer")
    require(main[2]["usable"] == 12, "no corroboration")
    require(
        main[4]["flags"] & 12 == 12 and frames[5]["skipped"] == 1, "conflict or gap missing"
    )
    require(main[5]["flags"] & 32, "clock limit missing")
    require(
        any(
            d["source"] == "Peer" and d["syncGain"] > 0 and not d["left"]
            for d in main[5]["disks"]
        ),
        "expected a clock-limited disk with recoverable lifetime",
    )
    require(
        not main[12]["usable"] and not main[13]["usable"],
        "silence or stale packet revived track",
    )
    require(main[15]["usable"] == 12 and not frames[16]["degraded"], "recovery failed")
    require([t["id"] for t in frames[17]["tracks"]] == [17, 23], "priority inversion")
    require(all(not t["usable"] for t in frames[-1]["tracks"]), "final expiry")
    require(frames[-1]["expiredIdle"] > 0 and frames[-1]["pulses"] > 0, "no idle transitions")


if __name__ == "__main__":
    data = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
    verify(data)
    print(
        f"Verified {len(data)} frames, {data[-1]['pulses']} pulses, "
        f"longest observed pulse gap {data[-1]['gap']} ms"
    )
