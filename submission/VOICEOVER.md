# BlindClock · Voiceover script

The 2:18 master uses on-screen captions and an instrumental score. These are optional recording cues. Leave the last beat of each section for the picture.

| Start | Narration |
|---|---|
| 0:00 | Can the car see the cyclist? The van blocks the view. A roadside sensor can see past it. |
| 0:07 | The sensor sends a position. It takes four hundred milliseconds to arrive. Then the radio cuts out. That last dot is now four metres off. |
| 0:17.5 | Rewind. What could the car actually know? BlindClock runs on QNX and draws a circle around the positions the cyclist could reach. |
| 0:25 | The circle grows as the message ages. Once its radius exceeds two metres, we lose precision. The lane might still be occupied. |
| 0:34 | A fresh report narrows the circle again. |
| 0:38 | Both messages took the same time to arrive. One clock is less certain. That estimate expires three hundred and seven milliseconds sooner. An arrival timer misses the difference. |
| 0:50 | Stop the roadside process. Object seventeen loses precision. Twenty-three keeps tracking. A new process restores the feed without restarting the service. |
| 0:59 | What happens when nobody asks for an update? Every twenty milliseconds, a QNX timer sends the service a pulse. It checks elapsed time while the client sleeps. |
| 1:12 | Here’s the guest test. The producer exits. The report expires. Possible occupancy remains. |
| 1:18 | Every pair of circles overlaps. But no single point fits all three. BlindClock flags the conflict and keeps each report. |
| 1:28 | Sixteen hundred vehicle windows, four sites, forty-five timing conditions. We replayed them on QNX. |
| 1:34 | On shared predictions, BlindClock made fewer large errors. The cost was coverage, about thirty-five percent. Some positions still fell outside the circles. |
| 1:45 | In four depot trials the reader always responds in time. Tighter clock bounds restore the first report, but a one-second gap remains. |
| 1:54 | Faster updates alone leave the first report expired. Only the combined fix passes all three checks. |
| 2:00 | One busy CPU. Raise the reader’s priority. Typical p ninety-nine drops from ten milliseconds to under point two. The trace shows the service running at the higher priority. |
| 2:12 | BlindClock. When the radio goes silent, uncertainty stays visible. |

