'use strict'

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
  const y = (pos) => 555 - 70 * pos
  // Pan at the ends of the five-second crossing to keep both markers in view.
  const top = Math.min(y(last) - 85, Math.max(-50, y(actual) - 915))
  c.setTransform(canvas.width / 1600, 0, 0, canvas.height / 1000, 0, 0)
  c.translate(0, -top)
  c.drawImage(street, -500, -300, 2600, 1440)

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
