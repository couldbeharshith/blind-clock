'use strict'
const total = 138,
  chapters = [
    [0, 'The blind corner'],
    [17.5, 'Rewind the crossing'],
    [38, 'Two clocks'],
    [50, 'Live testbed'],
    [59, 'Inside QNX'],
    [72, 'Producer exit'],
    [78, 'Sensor conflict'],
    [88, '1,600 vehicle windows'],
    [105, 'Which repair works?'],
    [120, 'CPU contention'],
    [132, 'BlindClock']
  ]
const seconds = (t) => Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0')
const indexAt = (t) => chapters.findLastIndex(([start]) => t >= start)
const phase = (t, a, b) => ease((t - a) / (b - a))

function logo(x, y, col = white, k = 1) {
  layer(
    x,
    y,
    () => {
      c.beginPath()
      c.arc(0, 0, 21, 0, pi * 1.5)
      c.strokeStyle = col
      c.lineWidth = 5
      c.stroke()
      path('M0 -11V0L11 7', null, col, 4)
      circle(16, -15, 5, orange)
      text('BlindClock', 35, 11, 32, col, 700)
    },
    k
  )
}

function tag(s, x, y, bg = ink, fg = white, align = 'left', size = 24) {
  c.font = '700 ' + size + 'px Inter,Arial'
  const w = c.measureText(s).width + 36
  const p = x - (align === 'right' ? w : align === 'center' ? w / 2 : 0)
  block(p, y - 31, w, 48, bg, 7)
  text(s, p + 18, y + 2, size, fg, 700)
}

function rail(t, words, credit) {
  block(0, 742, 1600, 158, ink)
  logo(74, 819)
  line(308, 782, 308, 857, '#456075', 1.5)
  text(words, 351, 818, 36, white, 600, 'left', 1198)
  text(credit, 352, 860, 23, '#aec5d2', 400, 'left', 1190)
  block(0, 895, 1600, 5, '#334c5d')
  block(0, 895, (1600 * t) / total, 5, mint)
  $('film').setAttribute('aria-label', words + '. ' + credit)
}

function title(s, sub, k = ink) {
  text(s, 84, 117, 67, k, 700, 'left', 1440)
  text(sub, 86, 174, 31, k === ink ? '#445966' : '#bfd3d8', 400, 'left', 1440)
}

function arrow(x, y, xx, yy, col, size = 10) {
  const angle = Math.atan2(yy - y, xx - x)
  line(x, y, xx, yy, col, 3)
  layer(xx, yy, () => path('M0 0L-16 -8V8Z', col), size / 10, angle)
}

function pin(x, y, tx, ty, words, bg = ink, fg = white, side = 'left') {
  const dx = tx > x ? 1 : -1
  line(x, y, tx - 16 * dx, ty - 8, bg, 3)
  line(tx - 16 * dx, ty - 8, tx, ty - 8, bg, 3)
  circle(x, y, 5, bg, white, 2)
  tag(words, tx, ty, bg, fg, side)
}

function replay(t) {
  // Animate positions between adjacent 50 ms observations. Decisions step at sample times.
  const frames = window.cases.crossing[13].frames
  const q = (t - 550) / 50,
    i = Math.floor(q + 1e-7),
    a = frames[i],
    b = frames[i + 1]
  // Never interpolate through the discontinuity when a replacement arrives.
  return a.map((n, j) => (j === 1 || (j === 4 && b[10] >= a[10]) ? mix(n, b[j], q - i) : n))
}

function crossing(t) {
  const rewind = phase(t, 17.5, 19.6)
  const ms =
    t < 17.5
      ? 550 + 600 * phase(t, 0, 5.5) + 850 * phase(t, 6, 11.8)
      : 2000 - 450 * rewind + 800 * phase(t, 24.6, 32.7) + 300 * phase(t, 33.5, 36)
  const f = replay(ms),
    now = 555 - 70 * f[1],
    old = 555 - 70 * (t >= 5.5 && t < 17.5 ? 4.25 : f[2])
  const zoom = 1 + 0.24 * phase(t, 5, 12) - 0.18 * phase(t, 18, 21) - 0.1 * phase(t, 26, 32)
  const cx = 800 + 167 * phase(t, 5, 12) - 125 * phase(t, 17.8, 21)
  const cy = 315 + 61 * phase(t, 0, 4) + 32 * phase(t, 6, 11) + 49 * phase(t, 21, 33)
  const X = (x) => (x - cx) * zoom + 800,
    Y = (y) => (y - cy) * zoom + 370
  c.save()
  c.translate(800, 370)
  c.scale(zoom, zoom)
  c.translate(-cx, -cy)
  c.drawImage(street, -500, -300, 2600, 1440)
  if (t < 6.2) {
    layer(
      0,
      0,
      () => {
        path('M391 549L502 287L512 -200H2030V203L854 428Z', '#0d263947')
        line(391, 549, 1040, now, '#f5efcfb3', 3, [12, 10])
        car(502, 287, true)
        for (let j = 0; j < 3; j++)
          circle(868, 208, 17 + ((t * 38 + j * 24) % 72), null, '#075e5099', 2)
        line(868, 208, 1040, now, teal, 3, [8, 7])
      },
      1,
      0,
      1 - phase(t, 5.4, 6.2)
    )
  }
  if (t >= 18.9) {
    layer(
      0,
      0,
      () => {
        block(-300, 432.5, 2550, 245, '#9dd7ff23')
        for (const y of [432.5, 677.5]) line(-300, y, 2200, y, '#edfaff', 2, [18, 12])
        const m = 555 - 70 * f[4],
          r = 70 * f[5],
          color = f[6] ? mint : orange
        circle(1040, m, r, f[6] ? '#30e3b05c' : '#f9753242', color, 4)
        c.save()
        c.beginPath()
        c.arc(1040, m, r, 0, pi * 2)
        c.clip()
        if (!f[6])
          for (let i = -800; i < 800; i += 17)
            line(1040 + i - 300, m + 500, 1040 + i + 300, m - 500, '#ffd6aa45', 2)
        c.restore()
        line(1040, m, 1040 + r, m, white, 2, [5, 5])
        circle(1040, m, 6, ink, white, 2)
      },
      1,
      0,
      phase(t, 18.9, 20.2)
    )
  }
  if (t > 5.3 && t < 19.8) {
    layer(
      0,
      0,
      () => {
        line(1040, old, 1040, now, '#f5bda3', 4, [8, 9])
        rider(1040, old, 0, true)
      },
      1,
      0,
      phase(t, 5.3, 6) * (1 - phase(t, 17.5, 18.5))
    )
  }
  rider(1040, now, ms * 0.013)
  c.restore()
  if (t < 5.5) {
    tag('Blind junction', 52, 66, ink, white, 'left', 27)
    pin(X(340), Y(527), X(261), Y(386), 'Waiting car', ink, white, 'right')
    pin(X(694), Y(325), X(565), Y(199), 'Parked van', ink, white, 'right')
    pin(X(1040), Y(now), X(1204), Math.max(62, Y(now) + 9), 'Cyclist', mint, ink)
    if (t > 2.5)
      layer(
        0,
        0,
        () => pin(X(865), Y(207), X(775), Y(94), 'Roadside sensor', ink, white, 'right'),
        1,
        0,
        phase(t, 2.5, 3)
      )
    rail(
      t,
      t < 2.5
        ? 'Can the car see the cyclist?'
        : 'The van blocks the view. A roadside sensor can see past it.',
      'QNX 8.0   /   Simulated sensors   /   The cyclist approaches at 5 metres per second.'
    )
  } else if (t < 17.5) {
    tag(
      ms < 1550 ? 'Message in transit' : ms < 1600 ? 'Report received' : 'Radio silent',
      52,
      66
    )
    const x = X(1040),
      y = Y(555 - 4.25 * 70),
      v = Y(now)
    pin(x - 18, y, x - 135, y - 55, 'Reported here', ink, white, 'right')
    if (t > 7.7)
      layer(
        0,
        0,
        () => {
          pin(x - 22, v, x - 147, v + 59, 'Cyclist now', mint, ink, 'right')
          let u = x + 130
          for (const pos of [y, v]) line(x + 44, pos, u + 19, pos, white, 2, [6, 6])
          line(u, y, u, v, white, 3)
          line(u - 10, y, u + 10, y, white, 4)
          line(u - 10, v, u + 10, v, white, 4)
          tag((4.25 - f[1]).toFixed(2) + ' m', u + 25, (y + v) / 2 + 8, orange, ink, 'left', 32)
        },
        1,
        0,
        phase(t, 7.7, 8.3)
      )
    const age = Math.round(ms - 1150)
    tag(age + ' ms old', 52, 125, paper, ink)
    rail(
      t,
      t < 9
        ? 'The sensor reports a position. The cyclist keeps moving.'
        : t < 12
          ? 'The last message took 400 ms to arrive.'
          : 'The radio goes silent. The last position is four metres off.',
      t < 12
        ? 'Follow the orange marker as the cyclist enters the lane.'
        : 'At 2.00 s   /   The last received position was measured 850 ms ago.'
    )
  } else {
    const valid = f[6] > 0
    if (t < 19.7) tag('↶   Rewind', 52, 66)
    else {
      tag(
        (ms / 1000).toFixed(2) +
          ' s    /    ' +
          (ms < 1600 ? 'Receiving' : ms < 2400 ? 'Radio silent' : 'Signal restored'),
        52,
        64,
        ink,
        white
      )
      const rad = f[5],
        mx = X(1040),
        my = Y(555 - 70 * f[4]),
        R = rad * 70 * zoom
      const yy = Math.max(134, Math.min(my, 637))
      pin(
        mx + R * 0.84,
        my - R * 0.54,
        Math.min(1374, mx + R + 62),
        yy - 76,
        rad.toFixed(2) + ' m radius',
        valid ? mint : orange,
        ink
      )
      layer(
        8,
        -258,
        () => {
          block(52, 479, 515, 217, ink, 16)
          text(
            valid ? 'Time until expiry' : 'Precision expired',
            82,
            531,
            30,
            valid ? mint : orange
          )
          text(
            valid ? f[6] + ' ms' : 'Lane may be occupied',
            82,
            587,
            valid ? 49 : 35,
            white,
            700,
            'left',
            452
          )
          block(83, 614, 452, 10, '#45586b', 5)
          block(83, 614, Math.min(452, (rad / 2) * 452), 10, valid ? mint : orange, 5)
          text('Radius', 83, 662, 24, '#b2c8d7', 400)
          text('2 m limit', 535, 662, 24, '#b2c8d7', 400, 'right')
        },
        0.74
      )
    }
    const j = t < 20 ? 0 : t < 25 ? 1 : !valid ? 3 : ms < 2400 ? 2 : 4
    rail(
      t,
      [
        'Rewind. What could the car have known?',
        'BlindClock projects where the cyclist could be.',
        'Without updates, the circle grows.',
        'The estimate expires. The cyclist could still be in the lane.',
        'A new report narrows the circle again.'
      ][j],
      [
        'BlindClock runs on QNX 8.0. It calculates how long a report stays useful.',
        'The circle grows with clock error, speed error and acceleration. We allow a 2 m radius.',
        'BlindClock predicts when the radius will exceed 2 m, even if no more messages arrive.',
        'The hatched area stays visible. Expired information cannot prove the road is clear.',
        'Signal restored at 2.40 s   /   Fresh evidence changes the estimate.'
      ][j]
    )
  }
}

function clocks(t) {
  block(0, 0, 1600, 900, paper)
  title(
    'Same age. Different lifetimes.',
    'Both reports arrive after 400 ms. One clock has a wider error bound.'
  )
  for (const i of [0, 1]) {
    const row = window.cases.crossing[i ? 16 : 10].frames.find((f) => f[0] === 1150)
    const x = i ? 1160 : 440,
      y = 419,
      u = phase(t, 38 + i * 0.5, 39.6 + i * 0.5)
    const color = i ? rust : teal
    text(i ? 'Clock 400 ms ahead' : 'Synchronized clock', x, 251, 32, color, 700, 'center')
    line(x - 279, y, x + 279, y, '#9cadb1', 2, [9, 7])
    const r = row[5] * 64 * u
    circle(x, y, r, i ? '#ffd8c4' : '#b9e9d6', color, 3)
    circle(x, y, 7, color)
    line(x, y, x + r, y, color, 3)
    if (t > 39.9) text(row[5].toFixed(2) + ' m', x, y + 40, 23, color, 600, 'center')
    const q = phase(t, 41, 42)
    block(x - 226, 586, 452, 14, '#d5dedb', 6)
    block(x - 226, 586, row[6] * 1.38 * q, 14, color, 6)
    layer(0, 0, () => text(row[6] + ' ms left', x, 680, 55, color, 700, 'center'), 1, 0, q)
  }
  line(800, 222, 800, 683, '#c7d1d1')
  rail(
    t,
    t < 41
      ? 'Wider clock bounds mean more possible positions.'
      : t < 46
        ? 'Same 2 m limit. One estimate expires 307 ms sooner.'
        : 'A timer started on arrival would treat them alike.',
    'QNX replay at 1.15 s   /   The right-hand report allows ±400 ms of timing error.'
  )
}

function footage(t, id, offset) {
  const lab = id === 'lab',
    v = $(id)
  block(0, 0, 1600, 900, lab ? '#d3dfdb' : '#102d35')
  const w = lab ? 1165 : 1464,
    h = w * (lab ? 750 / 1260 : 614 / 1280)
  if (v.readyState >= 2) {
    c.save()
    c.shadowColor = '#1022374d'
    c.shadowBlur = 25
    c.shadowOffsetY = 8
    const trim = 0
    c.drawImage(
      v,
      0,
      trim,
      v.videoWidth,
      v.videoHeight - trim,
      (1600 - w) / 2,
      (742 - h + trim) / 2,
      w,
      h - trim
    )
    c.restore()
  }
  if (lab) {
    const u = phase(t, 50.1, 50.4) * (1 - phase(t, 58.4, 58.9))
    layer(
      0,
      0,
      () => {
        const stop = t < 52.1,
          restart = t >= 55.5
        tag(stop ? 'Stop' : restart ? 'Restored' : 'Offline', 1567, 212, ink, white, 'right')
        arrow(1452, 230, 1334, 234, rust, 14)
      },
      1,
      0,
      u
    )
  } else if (t > 74) {
    layer(
      0,
      0,
      () => line(128, 506, 128 + 564 * phase(t, 74, 74.8), 506, mint, 4),
      1,
      0,
      phase(t, 74, 74.6)
    )
  }
  rail(
    t,
    lab
      ? t < 52.85
        ? 'Stop the roadside process on QNX.'
        : t < 55.5
          ? 'Object 17 loses precision. Object 23 keeps tracking.'
          : 'A new process restores the report. The service never restarted.'
      : 'The producer exited. BlindClock detected expiry on its own.',
    lab
      ? 'VMware recording   /   Three simulated sensors in separate QNX processes   /   Registered pulse notifications'
      : 'Recorded SSH output   /   QNX 8.0.0 x86_64 on VMware   /   tests/fault.c'
  )
}

function pulses(t) {
  block(0, 0, 1600, 900, navy)
  title(
    'What if the sensor process exits?',
    'A separate QNX service keeps time while the client sleeps.',
    white
  )
  const x0 = 368,
    x1 = 1460,
    dx = x1 - x0
  const clock = clamp((t - 61) / 8.5) * 400
  const X = (ms) => x0 + (dx * ms) / 400
  const y1 = 294,
    y2 = 451,
    y3 = 605
  for (const [label, desc, y] of [
    ['LiDAR producer', 'One report', y1],
    ['blindclockd', 'MsgReceive', y2],
    ['Client', 'No reads for 400 ms', y3]
  ]) {
    text(label, 86, y - 3, 31, white, 700)
    text(desc, 86, y + 34, 22, '#aac1ce', 400)
    line(x0, y, x1, y, '#506378', 2, [7, 8])
  }
  const h = phase(t, 59.6, 60.6)
  line(x0, y1, x0, mix(y1, y2, h), mint, 5)
  circle(x0, y1, 10, mint)
  circle(x0, mix(y1, y2, h), 11, mint)
  if (t < 62) text('MsgSend', 392, 383, 25, mint)
  if (t > 60.6) {
    layer(
      0,
      0,
      () => {
        line(x0 + 26, y1 - 12, x0 + 50, y1 + 12, orange, 5)
        line(x0 + 26, y1 + 12, x0 + 50, y1 - 12, orange, 5)
        text('Process exited', x0 + 75, y1 + 8, 26, orange)
      },
      1,
      0,
      phase(t, 60.6, 61)
    )
  }
  for (let i = 1; i <= 20; i++) {
    const x = X(i * 20),
      a = clamp((clock - i * 20 + 5) / 5)
    if (i % 5 === 0) text(i * 20 + ' ms', x, 685, 23, '#c7d6dc', 500, 'center')
    line(x, y2 - 12 - 16 * a, x, y2 + 12 + 16 * a, a ? (i < 8 ? mint : orange) : '#52677a', 4)
  }
  line(x0, y3, X(clock), y3, '#87a6ba', 4)
  circle(X(clock), y3, 8, white)
  if (t > 61 && t < 65) text('20 ms timer pulses', x0 + 448, 397, 29, mint, 600, 'center')
  if (clock >= 150) {
    const x = X(150)
    line(x, y2 - 94, x, y3 - 35, orange, 3, [6, 7])
    text('150 ms silence limit', x + 18, 358, 26, orange)
    if (clock >= 160) tag('Expired on pulse', x + 17, 542, orange, ink)
  }
  if (clock >= 400) {
    arrow(x1, y3 - 14, x1, y2 + 38, white, 12)
    text('Read result', x1 - 23, y3 - 35, 25, white, 600, 'right')
  }
  const i = t < 61.5 ? 0 : t < 64.4 ? 1 : t < 69.5 ? 2 : 3
  rail(
    t,
    [
      'A child process submits a report and exits.',
      'Every 20 ms, a timer asks the service to check the clock.',
      'A pulse detects expiry while the client is still asleep.',
      'A later read confirms the expiry. A fresh report restores service.'
    ][i],
    'Timing diagram   /   Pulses can arrive late. The service measures elapsed time with a monotonic clock.'
  )
}

function conflict(t) {
  block(0, 0, 1600, 900, paper)
  title(
    'Can three sensors all be right?',
    'Each sensor gives a range of possible locations for the same object.'
  )
  const R = 173,
    h = (1.9 * R * Math.sqrt(3)) / 2
  const x = 504,
    y = 337
  const pts = [
    [x - 0.95 * R, y],
    [x + 0.95 * R, y],
    [x, y + h]
  ]
  // Position the three disk centers in an inverted triangle.
  layer(
    30,
    92,
    () => {
      const colors = ['#228175', '#2860b7', '#ca581f']
      for (let i = 0; i < 3; i++) {
        const [a, b] = pts[i],
          k = phase(t, 78 + i * 0.62, 79 + i * 0.62)
        const r = R * k
        if (!r) continue
        circle(a, b, r, colors[i] + '29', colors[i], 3)
        circle(a, b, 7, colors[i])
        text('ABC'[i], a, b - 20, 30, colors[i], 700, 'center')
      }
      if (t > 81) {
        for (let j = 0; j < 3; j++) {
          const a = pts[j],
            b = pts[(j + 1) % 3]
          layer(
            0,
            0,
            () => {
              line(a[0], a[1], b[0], b[1], '#516673', 2, [7, 7])
              circle((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 7, ink)
            },
            1,
            0,
            phase(t, 81 + j * 0.35, 81.5 + j * 0.35)
          )
        }
      }
      if (t > 83)
        layer(
          0,
          0,
          () => {
            circle(x, y + h / 3, 29, null, rust, 4)
            pin(x + 27, y + h / 3, x + 355, y + h / 3 + 38, 'No shared point', rust, white)
          },
          1,
          0,
          phase(t, 83, 83.6)
        )
    },
    0.77
  )
  text('1 m', 939, 309, 75, ink, 700)
  text('radius per report', 941, 358, 30, '#465967', 400)
  text('1.9 m', 939, 520, 75, ink, 700)
  text('between each pair of centers', 941, 569, 30, '#465967', 400)
  rail(
    t,
    t < 83
      ? 'Every pair overlaps. Is there a point inside all three?'
      : 'No. BlindClock flags the conflict and keeps all three reports.',
    'QNX regression test   /   The smallest circle through all three centers needs a 1.097 m radius.'
  )
}

function drive(t) {
  block(0, 0, 1600, 900, paper)
  const { scores, distances } = window.study
  const v = scores.velocity,
    b = scores.blindclock
  const fmt = (n) => n.toLocaleString('en-US'),
    pct = (m) => ((100 * m.issued) / m.n).toFixed(1) + '%'
  if (t < 94) {
    title(
      '1,600 vehicle windows across four sites',
      'Ten seconds per vehicle    /    45 timing conditions    /    One mark per window'
    )
    const max = Math.max(...Object.values(distances).flat())
    Object.entries(distances).forEach(([name, values], j) => {
      const x0 = 86 + (j % 2) * 398,
        y0 = 251 + Math.floor(j / 2) * 241
      text(['Peachtree', 'Lankershim', 'US 101', 'I-80'][j], x0, y0, 28, ink, 700)
      values.forEach((distance, i) => {
        const x = x0 + (i % 20) * 18,
          y = y0 + 16 + Math.floor(i / 20) * 8.6
        const u = phase(t, 88 + j * 0.42, 89.5 + j * 0.42)
        block(x, y, 15, 6, '#ccdcd6', 1)
        if (u) block(x, y, Math.max(1.5, (15 * distance) / max) * u, 6, teal, 1)
      })
    })
    text('Recorded traffic', 920, 301, 44, ink, 700)
    text('Longer marks mean more movement.', 920, 354, 28, '#445966', 400)
    text(fmt(b.n), 910, 506, 94, teal, 700)
    text('prediction opportunities', 920, 560, 35, ink, 600)
    text('Delay  ×  clock offset  ×  outage', 920, 633, 30, '#445966', 500)
    rail(
      t,
      'We injected timing faults into recorded traffic, then replayed it on QNX.',
      'US DOT FHWA   /   NGSIM trajectories, adapted under CC BY-SA 3.0   /   Repeated observations with synthetic timing faults'
    )
  } else {
    title(
      'Position errors over two metres',
      fmt(v.paired) + ' frames where all three methods issued a prediction'
    )
    for (const [i, who, n, col, m] of [
      [0, 'Velocity', v.baseline_miss, rust, v],
      [1, 'Acceleration', scores.acceleration.baseline_miss, rust, scores.acceleration],
      [2, 'BlindClock', v.bc_miss, teal, b]
    ]) {
      const y = 306 + 98 * i,
        u = phase(t, 94 + i * 0.23, 95 + i * 0.23)
      text(who, 86, y + 12, 34, ink, 600)
      block(386, y - 20, 674, 40, '#d6dfde', 6)
      if (u) block(386, y - 20, (n / 44000) * 674 * u, 40, col, 6)
      text(fmt(Math.round(n * u)), 1219, y + 13, 43, col, 700, 'right')
      text(pct(m), 1505, y + 13, 39, ink, 600, 'right')
    }
    text('Errors', 1219, 237, 25, '#445966', 600, 'right')
    text('Total coverage', 1505, 237, 25, '#445966', 600, 'right')
    line(85, 578, 1515, 578, '#bccbc8')
    text('BlindClock withheld ' + fmt(b.n - b.issued) + ' predictions.', 86, 637, 36, ink, 700)
    text(
      fmt(b.live_outside) +
        ' of ' +
        fmt(b.issued) +
        ' issued disks missed the recorded position.',
      86,
      688,
      30,
      '#425b66',
      500
    )
    rail(
      t,
      t < 98
        ? 'The improvement came from fast sender clocks.'
        : t < 101.8
          ? 'The cost is coverage. It issued estimates only ' + pct(b) + ' of the time.'
          : 'Even a current estimate can miss. The motion bounds need calibration.',
      'Baseline cutoff 500 ms   /   Known clock error bound   /   Synthetic faults on recorded positions'
    )
  }
}

function repairScene(t) {
  block(0, 0, 1600, 900, paper)
  title(
    'Which repair works?',
    'Depot 17    /    Simulated roadside feed    /    Four recorded QNX 8.0 runs'
  )
  const cols = [115, 638, 938, 1212, 1474]
  for (const [i, label] of [
    'Feed change',
    'Lifetime',
    'Update gap',
    'Reader lag',
    'Verdict'
  ].entries()) {
    text(label, cols[i], 255, 30, ink, 700, i ? 'right' : 'left')
  }
  for (const [i, label] of ['Required', '≥ 100 ms', '≤ 600 ms', '≤ 50 ms', ''].entries()) {
    text(label, cols[i], 297, 24, '#415867', 500, i ? 'right' : 'left')
  }
  const trials = [
    ['Original', 0, 1000, 12],
    ['Clock only', 750, 1000, 9],
    ['Cadence only', 0, 500, 19],
    ['Both fixes', 750, 500, 14]
  ]
  trials.forEach(([name, life, gap, lag], i) => {
    const y = 321 + i * 98,
      ok = life >= 100 && gap <= 600 && lag <= 50
    layer(
      0,
      0,
      () => {
        block(86, y, 1428, 86, ok ? ink : white, 12)
        text(name, cols[0], y + 56, 34, ok ? white : ink, 700)
        for (const [j, v] of [life, gap, lag].entries()) {
          const good = [life >= 100, gap <= 600, lag <= 50][j]
          text(
            v + ' ms',
            cols[j + 1],
            y + 55,
            32,
            ok ? white : good ? teal : rust,
            600,
            'right'
          )
        }
        text(ok ? 'PASS' : 'FAIL', cols[4], y + 56, 32, ok ? mint : rust, 700, 'right')
      },
      1,
      0,
      phase(t, 105.3 + i * 2.8, 105.8 + i * 2.8)
    )
  })
  rail(
    t,
    t < 108.3
      ? 'The reader is fast enough. The first report is already expired.'
      : t < 111
        ? 'Tighter clock bounds help. The feed still goes quiet.'
        : t < 114
          ? 'Faster updates alone cannot fix the first report.'
          : 'Fix both. The reader needs no priority change here.',
    'Minimum lifetime on arrival   /   Longest dispatch gap   /   Worst expiry-to-READ time'
  )
}

function timingScene(t) {
  const absolute = t
  t -= 15
  block(0, 0, 1600, 900, navy)
  title(
    'When the CPU is busy',
    'One virtual CPU. A competing process runs while a client reads all 128 source slots.',
    white
  )
  text('99th percentile response time', 88, 257, 27, '#d0dce1')
  text('Shorter is faster', 1507, 257, 26, '#b6cbd4', 500, 'right')
  for (let i = 0; i < 3; i++) {
    const y = 356 + i * 131
    text('Run ' + (i + 1), 88, y + 22, 29, white)
    for (let j = 1; j < 3; j++) {
      const value = window.timings[i][j][1] / 1e6
      const x = 545,
        dy = y + 51 * (j - 1),
        k = phase(t, (j === 1 ? 105.7 : 109.4) + i * 0.12, (j === 1 ? 106.8 : 110.2) + i * 0.12)
      const col = j === 1 ? orange : mint
      const width =
        (value * 781 * k) / Math.max(11, ...window.timings.flat().map((t) => t[1] / 1e6))
      text('Priority ' + (9 + j), 285, dy + 9, 26, col, 600)
      block(x, dy - 12, 781, 24, '#2c4458', 4)
      if (k > 0) block(x, dy - 12, width, 24, col, 3)
      layer(
        0,
        0,
        () => text(value.toFixed(3) + ' ms', 1510, dy + 9, 28, col, 700, 'right'),
        1,
        0,
        k
      )
    }
  }
  const median = (j) =>
    (window.timings.map((run) => run[j][1]).sort((a, b) => a - b)[1] / 1e6).toFixed(2)
  rail(
    absolute,
    t < 109.5
      ? 'At equal priority, the median p99 is ' + median(1) + ' ms.'
      : t < 113.7
        ? 'One step up for the reader brings that to ' + median(2) + ' ms.'
        : 'Kernel traces show the service running at the reader’s priority.',
    t >= 113.7
      ? 'Separate QNX kernel capture   /   Service ran at priority 11 while the CPU worker stayed at 10.'
      : 'QNX 8.0 on VMware   /   2,000 reads per bar   /   Observed timings do not guarantee a deadline.'
  )
}

function finish(t) {
  block(0, 0, 1600, 900, ink)
  layer(0, 0, () => {
    c.beginPath()
    c.rect(890, 0, 710, 900)
    c.clip()
    c.translate(1236, 479)
    c.scale(1.32, 1.32)
    c.translate(-1040, -535)
    c.drawImage(street, -500, -300, 2600, 1440)
    circle(1040, 520, 213, '#ff9e5642', orange, 4)
    rider(1040, 538)
    rider(1040, 257, 0, true)
  })
  logo(132, 164, white, 2.05)
  text('When the radio', 87, 354, 83, white, 700)
  text('goes silent,', 87, 450, 83, white, 700)
  text('uncertainty stays', 87, 546, 83, mint, 700)
  text('visible.', 87, 642, 83, mint, 700)
  text('Built for QNX 8.0', 89, 793, 32, '#c5d9e0', 500)
  $('film').setAttribute(
    'aria-label',
    'BlindClock. When the radio goes silent, uncertainty stays visible.'
  )
}

function draw(t) {
  c.setTransform(canvas.width / 1600, 0, 0, canvas.height / 900, 0, 0)
  c.imageSmoothingQuality = 'medium'
  block(0, 0, 1600, 900, ink)
  if (t < 38) crossing(t)
  else if (t < 50) clocks(t)
  else if (t < 59) footage(t, 'lab')
  else if (t < 72) pulses(t)
  else if (t < 78) footage(t, 'fault')
  else if (t < 88) conflict(t)
  else if (t < 105) drive(t)
  else if (t < 120) repairScene(t)
  else if (t < 132) timingScene(t)
  else finish(t)
  // A short shutter wipe marks a change of experiment.
  for (const a of [38, 50, 59, 72, 78, 88, 105, 120, 132]) {
    if (Math.abs(t - a) < 0.25) {
      const x = phase(t, a - 0.25, a) * 1600,
        xx = phase(t, a, a + 0.25) * 1600
      block(xx, 0, x - xx, 900, ink)
      block(t < a ? x - 8 : xx, 0, 8, 900, mint)
    }
  }
}
