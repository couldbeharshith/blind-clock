# BlindClock — Where is the cyclist now? | QNX 8.0

A van hides a cyclist at a junction. By the time the car looks at its last report, the cyclist has moved four metres. How long should that position be trusted?

BlindClock runs on QNX 8.0. It turns delayed observations into a moving region of possible positions, estimates how long each report remains useful and keeps possible occupancy visible when a sensor disappears.

This demo shows an animated synthetic crossing, recorded QNX calculations, an actual producer-exit test and 1,600 recorded vehicle windows from four sites. Timing faults were injected. The scheduling results come from an x86_64 VMware guest with one virtual CPU. This prototype does not control a vehicle or establish a safety guarantee.

## Chapters

00:00 The hidden cyclist
00:18 Rewind the crossing
00:38 Two clocks, two expiry times
00:50 Stopping a live QNX producer
00:59 How QNX detects silence
01:12 Producer-exit test on QNX 8.0
01:18 When three sensors disagree
01:28 Testing 1,600 vehicle windows across four sites
01:45 Which repair works?
02:00 Scheduling under CPU contention
02:12 BlindClock

## Credits

U.S. Department of Transportation Federal Highway Administration (2016). [Next Generation Simulation (NGSIM) Vehicle Trajectories and Supporting Data](https://doi.org/10.21949/1504477), via ITS DataHub, accessed 13–14 December 2026. Selected 400 vehicle windows each from Peachtree, Lankershim, US 101 and I-80, translated and scaled the coordinates, plotted displacement and replayed them with simulated timing faults. The adapted data is available under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Original instrumental score and illustrations created for BlindClock. Codex assisted with implementation and production.
