// Ask: the course tutor beside the open lesson. A message can be typed, spoken or sent with a
// picture. The server answers from the whole course. Each part of an answer either names a
// section and quotes it, checked on the server, or is marked as going beyond the course.
// The conversation lives in this tab only and is never saved.
import { $, api, busy, escape as e, icon, place, time, toast } from './shared.js'
import { canRecord, recording, shrink } from './voice.js'
import { t } from './i18n.js'

const range = s => t('common.range', {from:time(s.start), to:time(s.end)})
// One conversation per student and course, kept while this tab stays open, so it survives
// moving between that course's lessons. A changed or restarted student gets a new one.
const kept = new Map()
// The conversation a link to another lesson was followed from. That lesson opens on Ask.
let followed = null

// ctx: {id, lesson, course, external, signal, state, video, speaker, pausedAt(), at(), open()}
// Beside an archive item, ctx has item (its id) in place of id and lesson, and starters() for its own ways in.
// A tool beside the box: an icon, named for a screen reader and on hover.
const tool = (name, glyph, label, toggles = false) => `<button type="button" class="ask-tool" data-${name} aria-label="${label}" title="${label}"
  ${toggles ? 'aria-pressed="false"' : ''}>${icon(glyph, 20)}</button>`

export function mountAsk(pane, ctx) {
  const {signal} = ctx
  const able = ctx.state.ask ?? {ai:false, voice:false, beyond:true}
  const key = `${ctx.state.shown}:${ctx.course.id}`
  if (!kept.has(key)) { kept.clear(); kept.set(key, []) }
  // Each exchange: {q, picture, reply, error}. Newest last.
  const turns = kept.get(key)
  for (const turn of turns) if (!turn.reply && !turn.error) turn.error = t('ask.interrupted')
  // A recording passes through three states: opening the microphone, taking sound, and being heard (put into words).
  let attached = null, waiting = false, take = null, opening = null, hearing = false

  pane.innerHTML = `<div class="ask-body"><div class="row-between"><h2>${t('ask.title')}</h2>
      <button class="text-link" data-ask-clear hidden>${t('ask.clear')}</button></div>
    <p class="helper ask-scope">${t(able.ai ? (able.beyond ? 'ask.scope.ai' : 'ask.scope.courseOnly') : 'ask.scope.offline', {course:e(ctx.course.title)})}</p>
    <p class="quiz-footer ask-privacy">${t(able.ai ? 'ask.privacy.ai' : 'ask.privacy.offline')}</p>
    <div class="ask-log" role="log" aria-label="${t('ask.log')}"></div>
    <div class="ask-starters"></div></div>
    <div class="ask-foot"><form class="ask-form" novalidate>
      <div class="ask-attached" hidden></div>
      <label class="visually-hidden" for="ask-q">${t('ask.label')}</label>
      <textarea id="ask-q" rows="2" maxlength="600" placeholder="${t(able.ai ? 'ask.placeholder' : 'ask.placeholder.offline')}" autocomplete="off"></textarea>
      <p class="helper ask-status" role="status"></p>
      <div class="ask-tools">
        ${able.ai && !ctx.external ? tool('ask-frame', 'focus', t('ask.frame'), true) : ''}
        ${able.ai ? `${tool('ask-file', 'image', t('ask.picture'))}
          <input type="file" accept="image/jpeg,image/png,image/webp" aria-label="${t('ask.picture')}" hidden>` : ''}
        ${able.voice && canRecord() ? tool('ask-mic', 'mic', t('ask.speak'), true) : ''}
        <button type="submit" class="button primary" data-ask-send>${t('ask.send')}</button>
      </div>
    </form></div>`
  const log = $('.ask-log', pane), form = $('.ask-form', pane), box = $('#ask-q', pane)
  const status = $('.ask-status', pane), holder = $('.ask-attached', pane), file = $('input[type=file]', pane)

  const scroller = $('.ask-body', pane)
  // What happened, for a screen reader. Routine news ("Answered.") is not also printed under the box.
  const say = (text, quiet = false) => { status.textContent = text; status.classList.toggle('visually-hidden', quiet) }
  // Brings an exchange to the top of the conversation: the panel scrolls on a wide screen, the page on a phone.
  function reveal(node) {
    if (!node) return
    if (scroller.scrollHeight > scroller.clientHeight + 1) scroller.scrollTop = node.offsetTop - 12
    else node.scrollIntoView({block:'nearest'})
  }
  // The box grows with what is typed, up to a few lines.
  const fit = () => { box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight + 2, 200) + 'px' }

  function drawAttached() {
    holder.hidden = !attached
    holder.innerHTML = attached ? `${attached.thumb ? `<img src="${e(attached.thumb)}" alt="">` : ''}
      <span>${e(attached.label)}</span>
      <button type="button" class="text-link" data-ask-detach>${t('ask.remove')}</button>` : ''
    $('[data-ask-frame]', pane)?.setAttribute('aria-pressed', String(attached?.kind === 'frame'))
  }

  // A source is in the lesson on screen now, which need not be the lesson the question was asked in:
  // the conversation is kept when a link to another lesson of the course is followed.
  // A source from the class archive names its item: a page of a document or a time in a class recording.
  const here = s => s.kind ? s.item === ctx.item : s.lesson === ctx.id
  const filed = s => s.kind === 'recording' ? Math.floor(s.start) : s.start
  // Where a source can be replayed: a jump in what is open, or a link to the section or the page elsewhere.
  const replayLink = s => s.kind
    ? here(s)
      ? `<button class="text-link" data-jump="${s.start}">${icon(s.kind === 'recording' ? 'replay' : 'file',16)}${
          t(s.kind === 'recording' ? 'ask.replayAt' : 'ask.goTo', {time:time(s.start), place:e(place(s.unit, s.start))})}</button>`
      : `<a class="text-link" data-ask-follow href="#archive/${e(s.item)}/${filed(s)}">${icon(s.kind === 'recording' ? 'play' : 'file',16)}${
          t('ask.openItem', {item:e(s.name), place:e(place(s.unit, s.start))})}</a>`
    : here(s)
      ? `<button class="text-link" data-jump="${s.start}">${icon('replay',16)}${t('ask.replayAt', {time:time(s.start)})}</button>`
      : `<a class="text-link" data-ask-follow href="#watch/${e(s.lesson)}/${s.topic}">${icon('play',16)}${t('ask.openLesson', {lesson:e(s.name)})}</a>`
  // A source's heading and where it is: a lesson section with its times, a page, or a stretch of a recording.
  const heading = s => s.kind ? s.kind === 'recording' ? e(s.name) : `${e(s.name)} · ${e(place(s.unit, s.start))}` : e(s.title)
  const whereabouts = s => s.kind
    ? `${t(s.kind === 'recording' ? 'ask.fromRecording' : 'ask.fromDocument')}${s.kind === 'recording' ? ' · '+range(s) : ''}`
    : `${here(s) ? '' : e(s.name)+' · '}${range(s)}`

  // The answer's paragraphs, then the sections they rest on, numbered in the order they are first used.
  function answer(turn, last) {
    const r = turn.reply
    if (r.mode === 'none') return `<p class="ask-none">${t(r.why === 'outside' ? 'ask.outside' : able.ai ? 'ask.uncovered' : 'ask.uncovered.offline')}</p>`
    const order = [...new Set(r.parts.filter(p => p.basis === 'course').map(p => p.n))]
    const number = n => order.indexOf(n) + 1
    const quotes = n => r.parts.filter(p => p.n === n).map(p => p.quote).filter((q, i, all) => q && all.indexOf(q) === i)
    const sources = order.map(n => r.sources.find(s => s.n === n)).filter(Boolean)
    const tongue = r.lang === 'hi' ? 'hi' : r.lang === 'hi-Latn' ? 'hi-Latn' : 'en'
    return `${r.mode === 'ai'
        ? `<div class="ask-text" lang="${tongue}">${r.parts.map(p => p.basis === 'course'
            ? `<p>${e(p.text)} <sup class="ask-cite"><span class="visually-hidden">${t('ask.sourceN', {n:number(p.n)})}</span><span aria-hidden="true">${number(p.n)}</span></sup></p>`
            : `<div class="ask-beyond"><span class="chip">${t('ask.beyond')}</span><p>${e(p.text)}</p></div>`).join('')}
          ${r.check ? `<div class="ask-check"><span class="ask-who">${t('ask.check')}</span><p>${e(r.check)}</p></div>` : ''}</div>`
        : `<p class="helper">${t(able.ai ? 'ask.matchUnchecked' : 'ask.match')}</p>`}
      ${sources.length ? `<details class="ask-sources" open><summary>${t('ask.sources')}</summary><ol>${sources.map(s => `<li>
        <div class="ask-source">${s.image ? `<img class="still" src="${e(s.image)}" width="1152" height="648" alt="${e(s.visual)}" loading="lazy">` : ''}
          <p><b><span class="ask-cite" aria-hidden="true">${number(s.n)}</span>${heading(s)}</b>
            <span class="ask-where">${whereabouts(s)}</span></p></div>
        ${quotes(s.n).map(q => `<blockquote>${e(q)}</blockquote>`).join('')}
        ${replayLink(s)}</li>`).join('')}</ol></details>` : ''}
      ${r.hinted.length ? `<p class="helper ask-hint">${icon('info',16)}<span>${t('ask.hinted', {titles:e(r.hinted.join(', '))})}</span></p>` : ''}
      ${r.mode === 'ai' ? `<div class="ask-actions">
        ${r.voice ? `<button class="button soft" data-ask-listen aria-pressed="false">${icon('volume',16)}${t('voice.listen')}</button>` : ''}
        ${last && !waiting ? `<button class="text-link" data-ask-more="deeper">${t('ask.more.deeper')}</button>
          <button class="text-link" data-ask-more="example">${t('ask.more.example')}</button>
          ${r.check ? '' : `<button class="text-link" data-ask-more="test">${t('ask.more.test')}</button>`}` : ''}</div>
        <p class="quiz-footer">${t(r.parts.some(p => p.basis === 'beyond') ? 'ask.aiNote.beyond' : 'ask.aiNote')}</p>` : ''}`
  }

  function draw() {
    log.innerHTML = turns.map((turn, i) => `<article class="ask-turn" data-turn="${i}">
      <div class="ask-q"><span class="ask-who">${t('ask.you')}</span>
        ${turn.picture?.thumb ? `<img src="${e(turn.picture.thumb)}" alt="${e(turn.picture.label)}">` : ''}<p>${e(turn.q)}</p></div>
      <div class="ask-a"><span class="ask-who">${t(turn.reply && turn.reply.mode !== 'ai' ? 'ask.fromCourse' : 'ask.fromTutor')}</span>
        ${turn.reply ? answer(turn, i === turns.length - 1) : turn.error ? `<p role="alert">${e(turn.error)}</p>
            <button class="text-link" data-ask-again="${i}">${t('ask.again')}</button>`
          : `<p class="ask-wait">${t('ask.thinking')}</p><div class="bars" aria-hidden="true"><i></i><i></i><i></i></div>`}</div></article>`).join('')
    $('[data-ask-clear]', pane).hidden = !turns.length
    starters()
    // While a recording is taken or heard nothing can be sent: its words belong in this message's box.
    for (const b of pane.querySelectorAll('.ask-tools button')) {
      b.disabled = 'askMic' in b.dataset ? hearing : waiting || 'askSend' in b.dataset && Boolean(take || hearing)
    }
    box.disabled = waiting
  }

  // Ways in for a learner who has not typed yet, about the section they are in.
  function starters() {
    const node = $('.ask-starters', pane)
    if (turns.length || !able.ai) { node.innerHTML = ''; node.dataset.for = ''; return }
    let mark, list, lead = 'ask.try'
    if (ctx.starters) {
      ({mark, list} = ctx.starters())
      lead = 'ask.tryItem'
    } else {
      const sec = ctx.at()
      const section = ctx.lesson.chapters.find(ch => sec < ch.end) ?? ctx.lesson.chapters[ctx.lesson.chapters.length - 1]
      mark = section.title
      list = ['ask.starter.key','ask.starter.example','ask.starter.mistake','ask.starter.test'].map(name => t(name, {title:section.title}))
    }
    if (node.dataset.for === mark) return
    node.dataset.for = mark
    node.innerHTML = `<p class="helper">${t(lead)}</p>
      ${list.map(text => `<button type="button" class="ask-starter" data-ask-starter>${e(text)}</button>`).join('')}`
  }

  async function send(question, picture) {
    if (waiting || !question.trim()) return
    ctx.speaker.stop()
    const now = ctx.pausedAt()
    // A question about a frame is about the moment that was attached, wherever the lesson is by now.
    const sec = picture?.kind === 'frame' ? picture.at : now
    const turn = {q:question.trim(), picture}
    // The exchanges before this one, so a follow-up or an answer to the tutor's question makes sense.
    const earlier = turns.filter(x => x.reply?.mode === 'ai').slice(-4)
      .map(x => ({q:x.q, a:[...x.reply.parts.map(p => p.text), x.reply.check].filter(Boolean).join('\n').slice(0, 4200)}))
    turns.push(turn)
    waiting = true
    draw()
    reveal(log.lastElementChild)
    say(t('ask.thinking'), true)
    try {
      turn.reply = await api('ask', {...(ctx.item ? {item:ctx.item} : {lesson:ctx.id}), at:sec, q:turn.q, earlier,
        ...(picture?.kind === 'frame' ? {frame:true} : picture ? {picture:picture.data} : {})}, {signal})
      say(t(turn.reply.mode === 'none' ? 'ask.noAnswer' : 'ask.answered'), true)
    } catch (err) {
      if (signal.aborted) return
      turn.error = err.message
      say('')
    }
    if (signal.aborted) return
    waiting = false
    draw()
    reveal(log.lastElementChild)
  }

  // The paused frame as a small preview. The server reads the frame itself, from the lesson file.
  function framePreview() {
    try {
      const canvas = document.createElement('canvas')
      canvas.width = 160
      canvas.height = 90
      canvas.getContext('2d').drawImage(ctx.video, 0, 0, 160, 90)
      return canvas.toDataURL('image/jpeg', .7)
    } catch { return '' }
  }

  async function microphone(button) {
    // The same button starts and stops, and says which it will do.
    const name = recording => {
      const label = t(recording ? 'ask.stopSpeaking' : 'ask.speak')
      button.innerHTML = icon(recording ? 'stop' : 'mic', 20)
      button.title = label
      button.setAttribute('aria-label', label)
      button.setAttribute('aria-pressed', String(recording))
    }
    // A press while the microphone is opening or the words are on their way does nothing:
    // a second recording would have no button to stop it.
    if (opening || hearing) return
    if (take) {
      const mine = take
      take = null
      hearing = true
      name(false)
      say(t('ask.hearing'))
      draw()
      try {
        const clip = await mine.finish()
        if (signal.aborted) return
        if (!clip) { say(t('ask.heardNothing')); return }
        const heard = await api('listen', clip, {signal})
        if (signal.aborted) return
        box.value = ((box.value.trim() ? box.value.trim()+' ' : '') + heard.text).slice(0, 600)
        fit()
        say(t('ask.heard'))
        box.focus()
      } finally {
        hearing = false
        if (!signal.aborted) draw()
      }
      return
    }
    ctx.speaker.stop()
    ctx.pausedAt()
    const mine = opening = recording()
    try {
      await mine.start(() => { if (take === mine) microphone(button).catch(err => say(err.message)) })
    } catch (err) {
      mine.cancel()
      throw new Error(t(err?.name === 'NotAllowedError' ? 'ask.micBlocked' : 'ask.micMissing'))
    } finally {
      opening = null
    }
    if (signal.aborted) { mine.cancel(); return }
    take = mine
    name(true)
    say(t('ask.listening'))
    draw()
  }

  form.addEventListener('submit', ev => {
    ev.preventDefault()
    if (waiting || take || hearing) return
    const question = box.value
    if (question.trim().length < 2) { say(t('error.code.ask_input')); box.focus(); return }
    const picture = attached
    attached = null
    box.value = ''
    fit()
    drawAttached()
    send(question, picture)
  }, {signal})
  box.addEventListener('input', fit, {signal})
  box.addEventListener('keydown', ev => {
    // Enter sends, as in any chat. Shift+Enter makes a new line. A Hindi keyboard mid-word is left alone.
    if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); form.requestSubmit() }
  }, {signal})
  file?.addEventListener('change', async () => {
    const chosen = file.files[0]
    file.value = ''
    if (!chosen) return
    try {
      const data = await shrink(chosen)
      attached = {kind:'own', data, thumb:data, label:t('ask.yourPicture')}
      drawAttached()
      box.focus()
    } catch { toast(t('error.code.ask_picture')) }
  }, {signal})
  pane.addEventListener('click', ev => {
    if (ev.target.closest('[data-ask-follow]')) followed = key
    const b = ev.target.closest('button')
    if (!b || b.disabled) return
    const d = b.dataset
    if ('askStarter' in d) send(b.textContent)
    if ('askMore' in d) send(t('ask.more.'+d.askMore+'.message'))
    if ('askFile' in d) file.click()
    if ('askFrame' in d) {
      if (attached?.kind === 'frame') attached = null
      else {
        const at = ctx.pausedAt()
        attached = {kind:'frame', at, thumb:framePreview(), label:t('ask.frameAt', {time:time(at)})}
      }
      drawAttached()
      box.focus()
    }
    if ('askDetach' in d) { attached = null; drawAttached(); box.focus() }
    if ('askMic' in d) microphone(b).catch(err => { if (!signal.aborted) say(err.message) })
    if ('askClear' in d && !waiting) { ctx.speaker.stop(); turns.length = 0; draw(); say(''); box.focus() }
    if ('askAgain' in d) {
      const [old] = turns.splice(Number(d.askAgain), 1)
      send(old.q, old.picture)
    }
    if ('askListen' in d) {
      const turn = turns[Number(b.closest('[data-turn]').dataset.turn)]
      busy(b, () => ctx.speaker.toggle(b, turn.reply.voice))
    }
  }, {signal})
  signal.addEventListener('abort', () => { take?.cancel(); opening?.cancel() })
  draw()
  if (followed === key) { followed = null; ctx.open() }
  // The starters name the section the learner is in, so they follow the lesson.
  return {update: starters}
}
