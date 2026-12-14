'use strict'
// Coordinates are in a 1600 x 900 camera. The junction has 70 units per metre.
const $ = (id) => document.getElementById(id),
  canvas = $('film')
let c = canvas.getContext('2d', { alpha: false })
const ink = '#102237',
  navy = '#13283f',
  paper = '#f0f3ee',
  mint = '#78f3c4',
  teal = '#046c5b',
  orange = '#ff8359',
  rust = '#be441f',
  yellow = '#ffcd52',
  white = '#ffffff',
  pi = Math.PI
const clamp = (v) => Math.min(1, Math.max(0, v)),
  mix = (x, y, u) => x + (y - x) * u

function ease(x) {
  x = clamp(x)
  return x * x * (3 - 2 * x)
}

function block(x, y, w, h, color, r = 0) {
  c.fillStyle = color
  if (!r) c.fillRect(x, y, w, h)
  else {
    c.beginPath()
    c.roundRect(x, y, w, h, r)
    c.fill()
  }
}

function path(p, fill, stroke, w = 1) {
  const q = new Path2D(p)
  if (fill) {
    c.fillStyle = fill
    c.fill(q)
  }
  if (stroke) {
    c.strokeStyle = stroke
    c.lineWidth = w
    c.stroke(q)
  }
}

function circle(x, y, r, fill, stroke, w = 1) {
  c.beginPath()
  c.arc(x, y, Math.max(0, r), 0, 2 * pi)
  if (fill) {
    c.fillStyle = fill
    c.fill()
  }
  if (stroke) {
    c.strokeStyle = stroke
    c.lineWidth = w
    c.stroke()
  }
}

function line(x, y, xx, yy, col, w = 2, dash = []) {
  c.beginPath()
  c.moveTo(x, y)
  c.lineTo(xx, yy)
  c.setLineDash(dash)
  c.strokeStyle = col
  c.lineWidth = w
  c.stroke()
  c.setLineDash([])
}

function layer(x, y, fn, scale = 1, rotation = 0, opacity = 1) {
  c.save()
  c.translate(x, y)
  c.rotate(rotation)
  c.scale(scale, scale)
  c.globalAlpha *= clamp(opacity)
  fn()
  c.restore()
}

function gradient(x, y, u, v, ...cols) {
  const g = c.createLinearGradient(x, y, u, v)
  cols.forEach((a, i) => g.addColorStop(i / (cols.length - 1), a))
  return g
}

function text(
  s,
  x,
  y,
  size,
  col = ink,
  bold = 600,
  align = 'left',
  max = 1600,
  font = 'Inter, Arial'
) {
  c.fillStyle = col
  c.font = bold + ' ' + size + 'px ' + font
  c.textAlign = align
  c.textBaseline = 'alphabetic'
  c.letterSpacing = (size > 54 ? -0.045 * size : size > 25 ? -0.023 * size : 0) + 'px'
  c.fillText(s, x, y, max)
  c.letterSpacing = '0px'
}
let seed = 43

function random() {
  seed = (seed * 16807) % 2147483647
  return seed / 2147483647
}

function tree(x, y, k) {
  layer(
    x,
    y,
    () => {
      for (let j = 0; j < 180; j++) {
        let a = random() * 2 * pi,
          r = Math.sqrt(random()) * 55
        circle(Math.cos(a) * r + 32, Math.sin(a) * r + 45, random() * 21 + 10, '#142e3842')
      }
      for (let j = 0; j < 530; j++) {
        let a = random() * 2 * pi,
          r = Math.sqrt(random()) * 65
        let u = Math.cos(a) * r,
          v = Math.sin(a) * r
        const palette = ['#164a42', '#205f4e', '#367b59', '#4f915c', '#80b268', '#b2cb70']
        circle(
          u,
          v,
          random() * 16 + 3,
          palette[
            Math.floor(
              clamp(0.56 - (u + v) / 220 + 0.38 * (random() - 0.5) - (0.13 * r) / 65) * 5.99
            )
          ]
        )
      }
      for (let j = 0; j < 520; j++) {
        let a = random() * 2 * pi,
          r = Math.sqrt(random()) * 68
        circle(Math.cos(a) * r, Math.sin(a) * r, random() * 4, '#fbfeac42')
      }
    },
    k
  )
}

function car(x, y, van = false) {
  layer(x, y, () => {
    const length = van ? 354 : 298,
      h = van ? 141 : 128,
      w = length
    c.shadowBlur = 19
    c.shadowColor = '#1c29399c'
    c.shadowOffsetX = 13
    c.shadowOffsetY = 22
    block(0, 0, w, h, '#21303e', 26)
    c.shadowColor = 'transparent'
    const base = van ? '#e5901c' : '#a9bac6',
      light = van ? '#ffe587' : '#fff',
      mid = van ? '#ffc449' : '#e4edf1'
    for (const a of [40, w - 83]) for (const b of [-3, h - 7]) block(a, b, 50, 10, '#1e2a32', 4)
    block(0, 0, w, h, gradient(0, 0, 0, h, light, mid, mid, base), van ? 17 : 32)
    block(5, 4, w - 11, h - 10, gradient(0, 0, 0, h, light, mid, mid, base), van ? 13 : 28)
    for (const side of [-1, 1])
      layer(0, side === 1 ? 0 : h, () => {
        if (side < 0) c.scale(1, -1)
        block(w - 16, 13, 10, 24, '#fefbe5', 5)
        block(2, 12, 7, 22, '#f15233', 3)
        block(w - 100, -11, 10, 18, mid, 5)
        block(w - 105, -10, 6, 16, '#1e3443', 4)
        line(32, 6, w - 40, 6, '#ffffff90', 2)
        block(20, 8, w - 140, 3, '#21374a35', 2)
      })
    const glass = gradient(0, 0, 30, h, '#607789', '#1b3445', '#142837')
    layer(w - 135, 0, () => {
      path('M2 10 L44 17 Q72 ' + h / 2 + ' 44 ' + (h - 17) + ' L2 ' + (h - 10) + 'Z', glass)
      path('M16 14L42 18L51 45L20 19Z', '#b9d5e272')
      block(60, 22, 59, 3, '#ffffff8a', 1)
      block(60, h - 25, 59, 2, '#1d374640', 1)
    })
    if (van) {
      block(15, 13, 211, h - 26, gradient(0, 10, 0, h, light, mid, '#efac32'), 9)
      for (let j = 0; j < 6; j++) {
        block(30, 21 + j * 18, 171, 6, '#89500e3b', 4)
        block(30, 24 + j * 18, 171, 4, '#ffe494', 4)
      }
      block(215, 10, 6, h - 20, '#d79427', 3)
      block(6, 12, 6, h - 24, '#ae6915', 2)
    } else {
      path('M40 17L102 9H195L170 31H63Z M40 111L102 119H195L170 97H63Z', glass)
      path('M38 21L75 23V105L38 107Q17 66 38 21', glass)
      block(70, 18, 102, 92, gradient(0, 15, 0, 110, '#fff', '#eef2f0', '#bacbd4'), 10)
      block(91, 26, 66, 76, glass, 8)
      path('M95 30H153V42L96 70Z', '#6e879477')
      block(4, 44, 4, 40, '#344653', 2)
    }
  })
}

function rider(x, y, phase = 0, ghost = false) {
  layer(x, y, () => {
    if (ghost) {
      circle(0, 0, 30, '#ea63364d', orange, 4)
      circle(0, 0, 10, orange, ink, 3)
      return
    }
    layer(9, 10, () => {
      block(-6, -57, 13, 124, '#17243872', 6)
      circle(3, 0, 23, '#17243872')
    })
    for (const offset of [-58, 22]) {
      block(-5, offset, 10, 47, '#0d1821', 4)
      block(-2, offset + 3, 2, 39, '#adc0bd', 2)
    }
    line(0, -37, 0, 45, '#ff9d2f', 7)
    line(-23, 33, 23, 33, ink, 5)
    for (const a of [-1, 1]) {
      let dy = Math.sin(phase) * a * 11
      line(0, -20, 11 * a, dy, '#182538', 13)
      block(a * 10 - 5, dy - 6, 10, 17, '#fcfbeb', 4)
      line(a * 13, 1, a * 24, 16, '#1654a2', 12)
      line(a * 24, 16, a * 21, 32, '#ffad75', 8)
      circle(a * 21, 32, 5, ink)
    }
    block(-17, -26, 34, 43, '#123460', 12)
    block(-19, -24, 38, 34, '#2477e3', 11)
    block(-14, -17, 28, 7, '#89bbff', 3)
    circle(1, 11, 14, '#0e213a')
    circle(0, 7, 13, '#fffbde')
    for (let j = -1; j <= 1; j++) block(6 * j - 1.5, -1, 3, 14, '#7693a2', 2)
  })
}

function makeStreet() {
  const tile = document.createElement('canvas'),
    prev = c
  tile.width = 3250
  tile.height = 1800
  c = tile.getContext('2d')
  c.scale(1.25, 1.25)
  c.translate(500, 300)
  block(-500, -300, 2600, 1440, '#c8cfca')
  for (let x = -500; x < 2100; x += 46)
    for (let y = -300; y < 1150; y += 46) {
      block(x, y, 44.7, 44.7, random() > 0.5 ? '#d3d9d1' : '#d8dcd3')
    }
  for (const [x, y, w, h] of [
    [-500, -300, 1340, 477],
    [1550, -300, 570, 490],
    [-500, 809, 1320, 350],
    [1560, 805, 555, 410]
  ]) {
    block(x, y, w, h, '#a4bc8e', 46)
    for (let j = 0; j < 5000; j++)
      circle(
        x + 20 + random() * (w - 40),
        y + 20 + random() * (h - 40),
        random() * 2,
        '#52764f36'
      )
  }
  const road =
    'M-520 266H808Q916 266 916 158V-310H1450V165Q1450 266 1554 266H2110V715H1550Q1450 715 1450 815V1160H916V815Q916 715 816 715H-520Z'
  path(road, '#53616c', '#a9b5b2', 18)
  path(road, gradient(-70, 0, 1480, 980, '#51616c', '#65717a', '#4e5c68'), '#f1f1df', 7)
  block(969, -300, 142, 1450, '#42796f')
  for (const [a, b] of [
    [-300, 535],
    [745, 415]
  ]) {
    block(963, a, 7, b, '#f9f6de')
    block(1111, a, 7, b, '#f9f6de')
    line(1280, a, 1280, a + b, '#f9f6debc', 6, [53, 42])
  }
  for (const y of [-135, 752]) {
    layer(1040, y, () => {
      for (const x of [-23, 23]) circle(x, 0, 13, null, '#f8f6dfc7', 4)
      path(
        'M-23 0L-11 -23L0 0L-23 0M-10 -17H15L0 0M23 0L12 -28H6M-17 -23H-6',
        null,
        '#f8f6dfc7',
        4
      )
      path('M-16 28L0 43L16 28', null, '#f8f6dfc7', 5)
    })
  }
  for (let j = 0; j < 7; j++) {
    block(1135 + j * 42, 182, 26, 73, '#efefdc')
    block(1135 + j * 42, 727, 26, 73, '#efefdc')
  }
  for (const x of [-510, 1498]) {
    let w = x < 0 ? 1372 : 660
    line(x, 443, x + w, 443, '#e7e4c8b8', 4, [36, 25])
    line(x, 676, x + w, 676, '#f4e5a5', 5)
    line(x, 687, x + w, 687, '#f4e5a5', 4)
    line(x, 287, x + w, 287, '#efd787', 5)
    for (let j = x + 8; j < x + w - 30; j += 375) block(j, 408, 5, 30, '#e8e9d8bb')
  }
  block(865, 469, 14, 176, '#ececdb')
  path('M542 544H627V523L682 557L627 591V570H542Z', '#e9ebdfac')
  for (let i = 0; i < 215000; i++) {
    let x = -500 + random() * 2600,
      y = -300 + random() * 1450
    block(
      x,
      y,
      1 + random() * 2,
      0.5 + random() * 1.6,
      random() > 0.5 ? '#fffecd21' : '#0b283726'
    )
  }
  for (const x of [21, 364, 709, 1719]) {
    block(x, 703, 45, 12, '#2c424b', 2)
    for (let i = 2; i < 43; i += 5) block(x + i, 705, 2, 8, '#75817e')
  }
  for (const [x, y] of [
    [6, 119],
    [157, 83],
    [572, 84],
    [704, 83],
    [839, 3],
    [1677, 83],
    [1576, 104],
    [318, 878],
    [510, 865],
    [707, 911],
    [744, 813],
    [1588, 889],
    [1758, 885],
    [442, -60]
  ]) {
    tree(x, y, 0.7 + random() * 0.6)
  }
  // Parked delivery van and stationary vehicle at the stop line approach.
  car(502, 287, true)
  car(102, 486)
  layer(868, 208, () => {
    line(0, 0, 54, 44, '#17334555', 10)
    circle(0, 0, 18, ink)
    circle(0, 0, 13, white)
    block(-5, -15, 10, 23, '#304357', 3)
    circle(0, 0, 6, mint)
  })
  c = prev
  return tile
}
const street = makeStreet()
