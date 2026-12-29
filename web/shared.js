import { t } from './i18n.js'

export const $ = (selector, root = document) => root.querySelector(selector)
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)]
export const escape = value => String(value ?? '').replace(/[&<>"']/g,
  c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const capital = s => s[0].toUpperCase() + s.slice(1)
export const time = n => {
  const s = Math.max(0, Math.floor(n || 0))
  const m = Math.floor(s/60), pad = v => String(v).padStart(2, '0')
  return s >= 3600 ? `${Math.floor(m/60)}:${pad(m%60)}:${pad(s%60)}` : `${m}:${pad(s%60)}`
}
// A place in an archive item as a reader names it: "Page 4", "Slide 3", or a time in a recording.
export const place = (unit, n) => unit === 'time' ? time(n) : t('archive.'+unit, {n:Math.round(n)})
export const duration = n => {
  const s = Math.round(n)
  if (s >= 3600) return [t('unit.hour',{n:Math.floor(s/3600)}), s%3600 >= 60 && t('unit.min',{n:Math.floor(s%3600/60)})].filter(Boolean).join(' ')
  return [s>=60 && t('unit.min',{n:Math.floor(s/60)}), s%60 && t('unit.sec',{n:s%60})].filter(Boolean).join(' ') || t('unit.sec',{n:0})
}
// Seconds on the player's clock. A YouTube lecture's duration counts its listed sections only.
export const span = l => l.length || l.duration
// A lecture course has no drawn cover, so it borrows the night-sky plate.
export const courseArt = (course, cls='') => `<img class="art ${cls}" width="800" height="320" src="/assets/art/${course.kind==='lecture'?'stars':course.id}.svg" alt="">`
// The moment strip: the lesson cut into its chapters. Blue is what has played, ink is the chapter cited.
// A YouTube lecture lists only some of its sections, so the strip shows those and skips what lies between.
export const strip = (lesson, at=0, cited=null) => `<div class="strip" aria-hidden="true">${lesson.chapters.map((ch,i)=>
  `<i ${i===cited?'class="cited" ':''}style="flex:${ch.end-ch.start}"><b style="width:${Math.max(0,Math.min(1,(at-ch.start)/(ch.end-ch.start)))*100}%"></b></i>`).join('')}</div>`
// One track per lesson, sized by its length, so the bar and the count beside it agree.
export const segments = c => `<div class="segments" aria-hidden="true">${c.lessons.map(l=>
  `<div class="track" style="flex:${l.duration}"><i style="width:${Math.min(l.seconds/l.duration,1)*100}%"></i></div>`).join('')}</div>`
export const chip = (kind, glyph, text) => `<span class="chip ${kind}">${icon(glyph,12)}${text}</span>`
// One answer choice. The letter stays Latin in every language.
export const option = (attr, n, text, pressed=false) => `<button class="option" aria-pressed="${pressed}" ${attr}="${n}">
  <i lang="en">${String.fromCharCode(65+n)}</i><span>${escape(text)}</span></button>`
export const findLesson = (state, id) => state.courses.flatMap(c => c.lessons).find(l => l.id === id)
export const owner = (state, id) => state.courses.find(c => c.lessons.some(l => l.id === id))
export const targetLesson = c => c.lessons.find(l => l.id === c.path[0])
// Returns a key. Show it with t('status.'+key).
export const lessonStatus = l => l.result === false ? 'revisit' :
  l.kind === 'diagnostic' && l.result ? 'checked' :
  l.watched ? 'watched' : l.seconds > 0 ? 'progress' : 'new'

const paths = {
  home:'M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',
  library:'M4 4v16M8 4v16m4-16v16m4-15 4.5 14',
  compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Zm-6-4-2.6 5.4L8 16l2.6-5.4Z',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5',
  check:'m4 12 5 5L20 6',
  checkCircle:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM8 12l3 3 5-6',
  close:'M5 5l14 14M19 5 5 19',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2',
  arrow:'M4 12h16M13 5l7 7-7 7',
  arrowUp:'M5 19 19 5M5 5h14v14',
  back:'M20 12H4m7-7-7 7 7 7',
  chevron:'m9 5 7 7-7 7',
  down:'m5 9 7 7 7-7',
  plus:'M5 12h14M12 5v14',
  book:'M12 6C8 3 4 4 2 5v14c2-1 6-2 10 1 4-3 8-2 10-1V5c-2-1-6-2-10 1v14',
  map:'m2 5 7-3 6 3 7-3v17l-7 3-6-3-7 3ZM9 2v17m6-14v17',
  timer:'M4 14a8 8 0 1 0 16 0 8 8 0 0 0-16 0Zm8 0 3-4m-5-8h4m3 6 2-2',
  replay:'M3 11a9 9 0 1 1 2 7M3 4v7h7',
  flag:'M5 21V4c5-5 9 4 15 0v10c-6 4-10-5-15 0',
  sliders:'M3 7h5m4 0h9M3 17h11m4 0h3M8 4v6h4V4Zm6 10v6h4v-6ZM3 7h1',
  globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2c6 6 6 14 0 20-6-6-6-14 0-20',
  layers:'m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5',
  pen:'m4 15 12-12 5 5L9 20l-6 1Zm9-9 5 5',
  link:'M9 15l6-6m-5-2 3-3a5 5 0 0 1 7 7l-3 3m-3 3-3 3a5 5 0 0 1-7-7l3-3',
  play:'M6 4.9Q6 3 7.8 4L20 11q1.8 1 0 2L7.8 20Q6 21 6 19.1Z',
  pause:'M5 4h5v16H5zM14 4h5v16h-5z',
  next:'M4 4v16l12-8Z M17 4h3v16h-3z',
  expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
  collapse:'M3 9h6V3m6 0v6h6m0 6h-6v6m-6 0v-6H3',
  theater:'M2 5h20v14H2Z',
  volume:'M3 9v6h4l6 5V4L7 9Zm13-1a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14',
  mute:'M3 9v6h4l6 5V4L7 9Zm13 0 6 6m0-6-6 6',
  cc:'M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2Zm6 5H7q-1 0-1 1v4q0 1 1 1h3m8-6h-3q-1 0-1 1v4q0 1 1 1h3',
  speed:'M2 16a10 10 0 1 1 20 0M6 16a6 6 0 1 1 12 0m-6 0 7-8',
  captions:'M4 4h16v16H4Zm4 5h8m-8 4h5m-5 4h7',
  quiz:'M5 4h14v17H5ZM9 4V2h6v2M9 13l2 2 4-5',
  bulb:'M9 17c0-3-4-4-4-8a7 7 0 1 1 14 0c0 4-4 5-4 8Zm1 4h4',
  keyboard:'M2 5h20v14H2Zm4 4h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M9 15h6',
  dots:'M5 12h.01M12 12h.01M19 12h.01',
  focus:'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
  user:'M3 21a9 8 0 0 1 18 0M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
  warning:'M12 8v5m0 4h.01M12 2 1 21h22Z',
  info:'M2 12a10 10 0 1 1 20 0 10 10 0 1 1-20 0Zm10-1v6m0-10h.01',
  mic:'M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0m-7 7v4',
  image:'M3 5h18v14H3Zm0 11 5-5 4 4 3-3 6 5M16 9.5h.01',
  stop:'M6 6h12v12H6Z',
  file:'M6 2h8l5 5v15H6ZM14 2v5h5M9 13h7M9 17h7',
  download:'M12 3v12m-5-5 5 5 5-5M4 21h16',
  archive:'M3 4h18v5H3Zm2 5v11h14V9M10 13h4',
}
export function icon(name, size=20) {
  const solid = ['play','pause','next'].includes(name)
  return `<svg class="icon" width="${size}" height="${size}" aria-hidden="true" viewBox="0 0 24 24"
    fill="${solid ? 'currentColor' : 'none'}" stroke="${solid ? 'none' : 'currentColor'}" stroke-width="1.85"
    stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
}

// The student this tab shows. The server refuses a change meant for another one.
let shown
export const showing = persona => { shown = persona }
export async function api(path, payload, options={}) {
  const headers = {...(payload === undefined ? {} : {'Content-Type':'application/json'}),
    ...(shown === undefined ? {} : {'X-Orbit-Shown':shown})}
  const response = await fetch('/api/'+path, {
    ...(payload === undefined ? {} : {method:'POST', body:JSON.stringify(payload)}),
    headers, ...options,
  })
  let data = {}, unread = false
  try { data = await response.json() } catch { unread = true }
  if (!response.ok) {
    // The server names each refusal with a code; the words come from the page's language.
    const key = ['staff.error.','error.code.'].map(k => k+data.code).find(k => t(k) !== k)
    if (data.code === 'persona_changed') window.dispatchEvent(new Event('orbit:persona'))
    throw Object.assign(new Error(key ? t(key, data) : data.error || t('error.save')),
      {status:response.status, code:data.code, wait:data.wait, known:Boolean(key)})
  }
  // A reply that says it worked but was cut short, or ran out of time on the way, is not an
  // answer: what it held is unknown, and an empty one must not be taken for what is saved.
  if (unread || data === null || typeof data !== 'object') throw Object.assign(new Error(t('error.save')), {status:response.status})
  return data
}

let toastTimer
export function toast(message, undo) {
  const box = $('#toast')
  box.textContent = message
  if(undo) {
    const button=document.createElement('button')
    button.textContent=t('common.undo')
    button.onclick=()=>busy(button,undo)
    box.append(button)
  }
  box.classList.add('visible')
  clearTimeout(toastTimer)
  function hide() {
    if(box.contains(document.activeElement)) {toastTimer=setTimeout(hide,2000);return}
    box.classList.remove('visible')
    box.replaceChildren()
  }
  toastTimer = setTimeout(hide, undo?8000:4200)
}

export function modal(content, cls='', onClose=null) {
  const dlg = $('#dialog')
  dlg.removeAttribute('data-locked')
  dlg.className = cls
  dlg.innerHTML = content
  dlg.onclose = onClose
  if (!dlg.open) dlg.showModal()
  dlg.scrollTop = 0
  const focus = $('[autofocus]',dlg) || $('#dialog-title',dlg)
  if (focus) {
    if (!focus.hasAttribute('autofocus')) focus.tabIndex = -1
    focus.focus({preventScroll:true})
  }
  return dlg
}
export function modalTitle(title) {
  return `<div class="modal-head"><h2 id="dialog-title">${escape(title)}</h2>
    <button type="button" class="icon-button" data-close aria-label="${t('common.close')}">${icon('close')}</button></div>`
}
export function dismiss() { if ($('#dialog').open) $('#dialog').close() }
// A dialog marked data-locked is waiting for an answer that decides what happens next. Its close
// button, its backdrop and Escape do nothing until the mark is taken off.
$('#dialog').addEventListener('cancel', e => { if (e.currentTarget.hasAttribute('data-locked')) e.preventDefault() })
$('#dialog').addEventListener('click', e => {
  if (e.currentTarget.hasAttribute('data-locked')) return
  if (e.target.closest('[data-close]')) dismiss()
  if (e.target === e.currentTarget) {
    const bounds = e.target.getBoundingClientRect()
    if (e.clientX < bounds.left || e.clientX > bounds.right || e.clientY < bounds.top || e.clientY > bounds.bottom) dismiss()
  }
})
export async function busy(button, fn) {
  if (button.disabled) return
  button.disabled = true
  button.setAttribute('aria-busy','true')
  try { await fn() } catch (err) { toast(err.message) }
  finally {
    button.disabled = false
    button.removeAttribute('aria-busy')
  }
}
