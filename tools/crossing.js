'use strict'

// Compare the same instant in three native replays. Only delay and outage change.
const signals = [...document.querySelectorAll('.options button')]
const runs = [
  [100, 0],
  [400, 0],
  [400, 800]
].map(([lag, outage]) =>
  window.cases.crossing.find(
    (row) => row.lag === lag && row.clock === 0 && row.outage === outage
  )
)
let selected = 2
let animation = 0
let pausedAt = null

function marker(label, y, side, color) {
  const size = Math.min(46, Math.max(30, 19000 / canvas.clientWidth))
  const x = 1040 + side * 75
  c.font = 'bold ' + size + 'px Arial'
  const w = c.measureText(label).width + 32
  const left = side > 0 ? x : x - w
  line(1040 + side * 22, y, x, y, color, 4)
  block(left, y - size * 0.8, w, size * 1.6, color, 12)
  text(label, left + w / 2, y + size * 0.35, size, ink, 700, 'center')
}

function drawCrossing(frame) {
  const [ms, actual, last, , center, radius, remaining] = frame
  const width = 1600
  const height = (width * canvas.clientHeight) / canvas.clientWidth
  c.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0)
  c.translate(0, (height - 900) / 2)
  c.drawImage(street, -500, -300, 2600, 1440)
  const y = (pos) => 555 - 70 * pos

  if ($('area').checked) {
    const predicted = y(center)
    circle(1040, predicted, radius * 70, '#68f5bd46', mint, 6)
    if (!remaining) {
      c.save()
      c.beginPath()
      c.arc(1040, predicted, radius * 70, 0, 2 * Math.PI)
      c.clip()
      for (let i = 80; i < 1900; i += 24)
        line(i - 300, predicted + 450, i + 300, predicted - 450, '#bdffda65', 3)
      c.restore()
    }
  }
  const previous = y(last)
  const currentY = y(actual)
  line(1040, previous, 1040, currentY, '#ffe1c7', 5, [10, 10])
  rider(1040, currentY, ms * 0.013)
  if (currentY - previous < 70) {
    circle(1040, previous, 20, null, orange, 6)
  } else {
    rider(1040, previous, 0, true)
  }
  marker('Last report', previous, 1, '#ffbb96')
  marker('Cyclist now', currentY, -1, white)
}

function updateCrossing() {
  const ms = Number($('seek').value)
  const frame = runs[selected].frames.find((row) => row[0] === ms)
  const [, actual, last, , , radius, remaining, , , , age] = frame
  $('time').textContent = (ms / 1000).toFixed(2) + ' s'
  $('error').textContent = Math.abs(actual - last).toFixed(2)
  $('age').textContent = age + ' ms old'
  $('status').textContent = remaining
    ? remaining + ' ms of precision left'
    : 'Precision expired'
  $('meaning').textContent = remaining
    ? 'BlindClock can still locate the cyclist within a ' + radius.toFixed(2) + ' m radius.'
    : 'BlindClock keeps a ' +
      radius.toFixed(2) +
      ' m circle around the cyclist’s predicted position.'
  drawCrossing(frame)
}

function pauseCrossing() {
  cancelAnimationFrame(animation)
  animation = 0
  $('play').setAttribute('aria-label', 'Play crossing')
  $('play').innerHTML =
    '<svg width="18" height="18" viewBox="0 0 20 20" fill="white" aria-hidden="true"><path d="M5 2L18 10 5 18Z"/></svg>'
}

$('play').onclick = () => {
  if (animation) {
    pausedAt = Number($('seek').value)
    return pauseCrossing()
  }
  const slider = $('seek')
  const start = pausedAt ?? Number(slider.min)
  pausedAt = null
  const stamp = performance.now()
  $('play').setAttribute('aria-label', 'Pause crossing')
  $('play').innerHTML =
    '<svg width="18" height="18" viewBox="0 0 20 20" fill="white" aria-hidden="true"><path d="M4 2H8V18H4ZM12 2H16V18H12Z"/></svg>'
  // Slow the 50 ms samples down fourfold so the dropout is easy to see.
  function tick(now) {
    const elapsed = Math.max(0, now - stamp) / 4
    const ms = start + Math.floor(elapsed / 50) * 50
    if (ms !== Number(slider.value)) {
      slider.value = ms
      updateCrossing()
    }
    if (ms >= Number(slider.max)) return pauseCrossing()
    // Smooth only the simulated rider. QNX decisions step on recorded samples.
    const frames = runs[selected].frames
    const i = frames.findIndex((row) => row[0] === ms)
    const frame = frames[i].slice()
    frame[1] = mix(frame[1], frames[i + 1][1], (elapsed % 50) / 50)
    drawCrossing(frame)
    animation = requestAnimationFrame(tick)
  }
  animation = requestAnimationFrame(tick)
}

signals.forEach(
  (button, i) =>
    (button.onclick = () => {
      pauseCrossing()
      pausedAt = null
      selected = i
      signals.forEach((b, index) => b.setAttribute('aria-pressed', index === i))
      // Outside the outage the two slower feeds are identical.
      if (+$('seek').value < 1600 || +$('seek').value >= 2400) $('seek').value = 2000
      updateCrossing()
    })
)
$('seek').oninput = () => {
  pauseCrossing()
  pausedAt = +$('seek').value === +$('seek').max ? null : +$('seek').value
  updateCrossing()
}
$('area').onchange = updateCrossing
pauseCrossing()
new ResizeObserver(() => {
  canvas.width = Math.round(canvas.clientWidth * devicePixelRatio)
  canvas.height = Math.round(canvas.clientHeight * devicePixelRatio)
  updateCrossing()
}).observe(canvas)
