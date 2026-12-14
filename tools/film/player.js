'use strict'
const score = $('score'),
  play = $('play'),
  seek = $('seek'),
  menu = $('chapter')
let current = 0,
  playing = false,
  stamp = 0,
  start = 0,
  raf = 0
for (const [t, s] of chapters) menu.add(new Option(seconds(t) + '   ' + s, t))

function clipAt(t) {
  if (t >= 50 && t < 59) return [$('lab'), t - 50]
  if (t >= 72 && t < 78) return [$('fault'), t - 72]
  return [null, 0]
}

async function renderFrame(t) {
  const [clip, offset] = clipAt(t)
  if (clip) {
    if (clip.error) throw Error('Cannot decode ' + clip.src)
    if (clip.readyState < 2 || Math.abs(clip.currentTime - offset) > 0.002 || clip.seeking) {
      await new Promise((ok, fail) => {
        clip.addEventListener('seeked', ok, { once: true })
        clip.currentTime = offset
      })
    }
  }
  draw(t)
}

function display(t) {
  current = Math.max(0, Math.min(t, total))
  seek.value = current
  menu.selectedIndex = indexAt(current)
  $('time').textContent = seconds(current) + ' / ' + seconds(total)
  const [clip, offset] = clipAt(current)
  for (const v of [$('lab'), $('fault')]) {
    if (v !== clip) {
      if (!v.paused) v.pause()
      continue
    }
    if (Math.abs(v.currentTime - offset) > 0.12 && !v.seeking) v.currentTime = offset
    if (playing && v.paused) v.play().catch(() => {})
  }
  draw(current)
  const caption = canvas.getAttribute('aria-label')
  if ($('words').textContent !== caption) $('words').textContent = caption
}

function tick() {
  const t = start + (performance.now() - stamp) * 0.001
  display(t)
  if (t >= total) pause()
  else raf = requestAnimationFrame(tick)
}

function pause() {
  cancelAnimationFrame(raf)
  playing = false
  score.pause()
  $('lab').pause()
  $('fault').pause()
  play.textContent = current === total ? 'Replay' : 'Play'
}

function resume() {
  if (current === total) current = 0
  start = current
  stamp = performance.now()
  playing = true
  score.currentTime = current
  score.play().catch(() => {})
  play.textContent = 'Pause'
  tick()
}

function jump(t) {
  const run = playing
  pause()
  display(t)
  score.currentTime = current
  if (run) resume()
}
play.onclick = canvas.onclick = () => (playing ? pause() : resume())
seek.oninput = () => jump(+seek.value)
menu.onchange = () => jump(+menu.value + 0.28)
$('sound').onclick = () => {
  score.muted = !score.muted
  $('sound').textContent = score.muted ? 'Sound off' : 'Sound on'
  $('sound').setAttribute('aria-pressed', String(!score.muted))
}
$('full').onclick = () =>
  document.fullscreenElement ? document.exitFullscreen() : $('stage').requestFullscreen()
document.addEventListener('keydown', (e) => {
  if ($('experiment').open || e.target.matches('select,input')) return
  if (e.target.matches('button') && e.code === 'Space') return
  if (e.code === 'Space') {
    e.preventDefault()
    play.click()
  }
  if (e.key === 'ArrowRight') jump(current + 5)
  if (e.key === 'ArrowLeft') jump(current - 5)
  if (e.key === 'f') $('full').click()
})
for (const v of [$('lab'), $('fault')])
  v.onseeked = () => {
    if (!playing) draw(current)
  }
const dialog = $('experiment'),
  frame = $('experimentframe')
let resumeAfter = false

function openPanel(session) {
  $('hint').textContent = session
    ? 'Recorded guest telemetry. Drag the slider to inspect a fault.'
    : 'Change a setting to compare outcomes.'
  resumeAfter = playing
  pause()
  dialog.showModal()
  if (session) frame.srcdoc = window.embeddedSession
  else if (frame.dataset.mode !== 'lab') {
    if (window.embeddedLab) frame.srcdoc = window.embeddedLab
    else frame.src = frame.dataset.path
  }
  frame.dataset.mode = session ? 'session' : 'lab'
}
$('try').onclick = () => openPanel(false)
if ($('session')) $('session').onclick = () => openPanel(true)
$('back').onclick = () => dialog.close()
dialog.onclose = () => {
  if (resumeAfter) resume()
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden && playing) pause()
})
display(0)
