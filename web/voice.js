// Sound for Ask and for explanations: one clip playing at a time, and a short recording of a spoken question.
import { api, icon, toast } from './shared.js'
import { t } from './i18n.js'

// Plays what a Listen button asks for. A second press stops it; another button takes over.
// A long text comes as several clips, played in order: the first starts as soon as it is ready
// and the next is fetched while it plays.
export function listener(signal) {
  const audio = new Audio()
  // The button in charge, what it plays, and which piece is playing.
  let live = null, voice = null, index = 0
  const label = (button, playing) => {
    button.innerHTML = `${icon(playing ? 'stop' : 'volume', 16)}${t(playing ? 'voice.stop' : 'voice.listen')}`
    button.setAttribute('aria-pressed', String(playing))
  }
  function stop() {
    audio.pause()
    if (live?.isConnected) label(live, false)
    live = voice = null
  }
  // The address of one piece. The server sends them all when the clips exist, or signed words to ask with.
  function piece(v, i) {
    v.got ??= Array.isArray(v.src) ? v.src.map(src => Promise.resolve(src)) : []
    if (!v.got[i]) {
      v.got[i] = api('speak', {text:v.text, lang:v.lang, token:v.token, piece:i}, {signal}).then(made => made.src)
      // A piece that failed is asked for again on the next press.
      v.got[i].catch(() => { v.got[i] = null })
    }
    return v.got[i]
  }
  async function play(v, i) {
    const src = await piece(v, i)
    if (voice !== v || signal.aborted) return
    index = i
    audio.src = src
    await audio.play()
    if (i + 1 < v.pieces) piece(v, i + 1).catch(() => {})
  }
  audio.addEventListener('ended', () => {
    const v = voice
    if (!v || index + 1 >= v.pieces) { stop(); return }
    play(v, index + 1).catch(err => { if (voice === v) { stop(); toast(err.code ? err.message : t('voice.cannotPlay')) } })
  })
  audio.addEventListener('error', () => { if (voice) stop() })
  // A clip whose button has left the screen has no way to be stopped, so it stops itself.
  audio.addEventListener('timeupdate', () => { if (live && live.offsetParent === null) stop() })
  signal.addEventListener('abort', () => { stop(); audio.removeAttribute('src') })
  return {
    stop,
    // v is what the server sent: {src:[…], pieces}, or {text, lang, token, pieces}.
    async toggle(button, v) {
      if (live === button) { stop(); return }
      stop()
      live = button
      voice = v
      v.pieces ??= 1
      try {
        await play(v, 0)
      } catch (err) {
        if (voice === v) stop()
        throw err.code ? err : new Error(t('voice.cannotPlay'))
      }
      if (voice === v && button.isConnected) label(button, true)
    },
  }
}

const KINDS = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus', 'audio/webm']
export const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder
  && KINDS.some(k => MediaRecorder.isTypeSupported(k)))

// One recording of at most `limit` seconds. start() resolves once the microphone is open;
// finish() resolves with {audio, type} for the server, or null when nothing was recorded.
export function recording(limit = 25) {
  let recorder, stream, timer, done, cancelled = false
  const chunks = []
  const release = () => { clearTimeout(timer); stream?.getTracks().forEach(track => track.stop()) }
  return {
    async start(onLimit) {
      stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1, echoCancellation:true, noiseSuppression:true}})
      // Cancelled while the browser was still asking for the microphone: it must not stay on.
      if (cancelled) { release(); return }
      const type = KINDS.find(k => MediaRecorder.isTypeSupported(k))
      recorder = new MediaRecorder(stream, {mimeType:type, audioBitsPerSecond:32000})
      recorder.ondataavailable = ev => { if (ev.data.size) chunks.push(ev.data) }
      done = new Promise(resolve => { recorder.onstop = resolve })
      recorder.start()
      timer = setTimeout(onLimit, limit * 1000)
    },
    async finish() {
      if (!recorder) { release(); return null }
      if (recorder.state !== 'inactive') recorder.stop()
      await done
      release()
      const blob = new Blob(chunks, {type:recorder.mimeType})
      if (blob.size < 800) return null
      const bytes = new Uint8Array(await blob.arrayBuffer())
      let binary = ''
      for (let i = 0; i < bytes.length; i += 32768) binary += String.fromCharCode(...bytes.subarray(i, i + 32768))
      return {audio:btoa(binary), type:recorder.mimeType}
    },
    cancel() { cancelled = true; try { if (recorder?.state !== 'inactive') recorder?.stop() } catch {} release() },
  }
}

// A chosen photo as a JPEG data URL no longer than `edge` on a side, small enough to send.
export async function shrink(file, edge = 1024) {
  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, edge / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(bitmap.width * scale))
  canvas.height = Math.max(1, Math.round(bitmap.height * scale))
  const pen = canvas.getContext('2d')
  // A transparent picture gets a white ground, as paper would be.
  pen.fillStyle = '#fff'
  pen.fillRect(0, 0, canvas.width, canvas.height)
  pen.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close?.()
  return canvas.toDataURL('image/jpeg', .82)
}
