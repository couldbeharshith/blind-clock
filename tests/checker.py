"""Synthetic unit fixtures for check.verify. Never written as a capture."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check import verify


def fixture():
    events = [
        "Blind junction",
        "Roadside detects crossing",
        "Repeated packet",
        "Peer corroborates",
        "Late sequence",
        "Conflicting location",
        "Clock uncertainty spikes",
        *(["Link fading"] * 6),
        "Radio silence",
        "Stale on arrival",
        "Roadside recovers",
        "Fresh agreement",
        "Local track enters queue",
        "All streams silent",
    ]
    results = "read accepted duplicate accepted reordered gap accepted".split()
    results += ["read"] * 7 + ["accepted"] * 4 + ["read"]
    frames = []
    for i, (event, result) in enumerate(zip(events, results)):
        mask = [0, 8, 8, 12, 12, 12, 8, 8, 8, 8, 8, 8, 0, 0, 0, 8, 12, 12, 0][i]

        def disk(name, live):
            return dict(
                source=name,
                r=1,
                age=[0, 0],
                flags=0 if live else 2,
                left=int(bool(live)),
                syncGain=100,
            )

        disks = [disk("Roadside", mask & 8)]
        if i >= 3:
            disks.append(disk("Peer", mask & 4))
        flags = {1: 1, 2: 1, 5: 12, 6: 32}.get(i, 0)
        if any(d["flags"] for d in disks):
            flags |= 2
        track = dict(id=17, priority=5000, flags=flags, usable=mask, expected=12, disks=disks)
        tracks = [track] if i else []
        if i >= 17:
            tracks.append(
                dict(
                    id=23,
                    priority=50,
                    flags=0 if i == 17 else 2,
                    expected=1,
                    usable=int(i == 17),
                    disks=[disk("LiDAR", i == 17)],
                )
            )
        frames.append(
            dict(
                event=event,
                result=result,
                time=i,
                pulses=i,
                gap=i,
                expiredIdle=int(i == 18),
                skipped=int(i >= 5),
                degraded=int(i != 16),
                possible=[0] * 16,
                unknown=[0xFFFFFFFF] * 16,
                tracks=tracks,
            )
        )
    return frames


class Checker(unittest.TestCase):
    def test_shape(self):
        verify(fixture())

    def test_mutations(self):
        for change in [
            lambda f: f.pop(),
            lambda f: f[0]["unknown"].__setitem__(2, 0),
            lambda f: f[4].update(result="accepted"),
            lambda f: f[5]["tracks"][0].update(flags=4),
            lambda f: f[6]["tracks"][0]["disks"][1].update(syncGain=0),
            lambda f: f[14]["tracks"][0].update(usable=8),
            lambda f: f[17]["tracks"].reverse(),
            lambda f: f[18].update(expiredIdle=0),
        ]:
            frames = fixture()
            change(frames)
            with self.assertRaises(ValueError):
                verify(frames)


if __name__ == "__main__":
    unittest.main()
