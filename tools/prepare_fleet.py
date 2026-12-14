"""Deterministic Peachtree sample. See docs/VALIDATION.md for data attribution."""

import collections
import csv
import math
from pathlib import Path
import subprocess


def window(a):
    # Skip ambiguous duplicate frames and discontinuities. No prediction errors used.
    counts = collections.Counter(r[0] for r in a)
    valid = [r for r in sorted(a) if counts[r[0]] == 1]
    length = 1
    for j, (u, v) in enumerate(zip(valid, valid[1:])):
        length = (
            length + 1
            if (v[0] - u[0] == 1 and v[1] - u[1] == 100 and math.dist(u[2:], v[2:]) < 12)
            else 1
        )
        if length == 100:
            return valid[j - 98 : j + 2]


def peachtree():
    tracks = collections.defaultdict(list)
    Path("build").mkdir(exist_ok=True)
    for lo, hi, path in [(1, 400, "build/atlanta.csv"), (401, 900, "build/atlanta2.csv")]:
        if not Path(path).exists():
            url = (
                "https://data.transportation.gov/resource/8ect-6jqj.csv?"
                "$select=vehicle_id,frame_id,global_time,global_x,global_y"
                f"&$where=location=%27peachtree%27%20and%20vehicle_id%20between%20{lo}%20and%20{hi}&$limit=900000"
            )
            subprocess.run(["curl.exe", "-fsSL", "--retry", "2", url, "-o", path], check=True)
        with open(path, newline="") as file:
            for k, f, t, x, y in list(csv.reader(file))[1:]:
                if int(k) != 352:
                    tracks[int(k)].append((int(f), int(t), float(x), float(y)))

    chosen = [(k, w) for k in sorted(tracks) if (w := window(tracks[k]))]
    print(len(chosen), "eligible tracks")
    assert len(chosen) >= 400
    with open("tests/fleet.csv", "w", newline="") as out:
        for k, w in chosen[:400]:
            for f, t, x, y in w:
                out.write(f"{k},{f},{x:.3f},{y:.3f}\n")


if __name__ == "__main__":
    peachtree()
