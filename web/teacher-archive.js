// The class archive, for a teacher: add a recording or a document to a course, see what was read
// from it, give a recording its words, and rename, move or delete an item.
import { $, $$, duration, escape as esc, icon, place, toast } from './shared.js'
import { locale, t, tn } from './i18n.js'

const T = (key, vars) => t('staff.archive.' + key, vars)
const N = (key, n, vars) => tn('staff.archive.' + key, n, vars)
const mb = bytes => bytes >= 1e6 ? (bytes/1e6).toFixed(bytes >= 1e7 ? 0 : 1)+' MB' : Math.max(1, Math.round(bytes/1e3))+' kB'
const rupees = n => new Intl.NumberFormat(locale(), {style:'currency', currency:'INR', maximumFractionDigits:2}).format(n)
const ending = name => name.includes('.') ? name.split('.').pop().toLowerCase() : ''
const busyStates = ['empty', 'arriving', 'reading', 'hearing']

// tools: {teacher, courses, courseTitle, sessions, submit, problem, live()} from the staff page.
// live() is false once the teacher has moved to another page, so nothing is drawn or asked again.
export async function archivePage(main, tools) {
  const {teacher, courses, courseTitle, sessions, submit, problem, live} = tools
  let listing = await teacher('archive')
  if (!live()) return
  let timer = null
  const kinds = listing.types
  const kindOf = name => kinds.recording.includes(ending(name)) ? 'recording' : kinds.document.includes(ending(name)) ? 'document' : null
  const classesOf = course => sessions().filter(s => s.course === course)
  const options = (course, chosen) => `<option value="">${T('noClass')}</option>${classesOf(course).map(s =>
    `<option value="${esc(s.id)}" ${s.id === chosen ? 'selected' : ''}>${esc(s.title)}</option>`).join('')}`
  const about = i => [i.kind === 'recording' ? T('recording') : `<span lang="en">${esc(i.ext.toUpperCase())}</span>`,
    i.size ? i.kind === 'recording' ? duration(i.size) : tn('archive.count.'+i.unit, i.size) : '', i.bytes ? mb(i.bytes) : ''].filter(Boolean).join(' · ')

  function status(i) {
    const chip = (style, glyph, text) => `<span class="chip ${style}">${icon(glyph, 14)}${text}</span>`
    if (i.state === 'ready') return chip('pass', 'check', N('passages', i.passages))
      + (i.words === 'speech' ? chip('', 'info', T('bySpeech')) : i.words === 'captions' ? chip('', 'captions', T('byCaptions')) : '')
    if (i.state === 'kept') return chip('warn', 'info', T(i.kind === 'recording' ? 'kept.recording' : 'kept.document'))
    if (i.state === 'failed') return chip('fail', 'close', T('failed')) + `<span class="archive-why">${T('note.'+(i.note || 'archive_unreadable'))}</span>`
    if (i.state === 'hearing') return chip('', 'clock', T('hearing', {n:Number(i.note) || 0}))
    return chip('', 'clock', T(i.state === 'reading' ? 'reading' : 'arriving'))
  }

  function row(i) {
    const wordless = i.kind === 'recording' && ['kept', 'failed'].includes(i.state) && i.size
    return `<article data-item="${esc(i.id)}" data-state="${i.state}">
      <p class="muted">${courseTitle({id:i.course, title:i.courseTitle})} · ${about(i)}</p>
      <h3 tabindex="-1">${esc(i.title)}</h3>
      <p class="archive-status" aria-live="polite">${status(i)}</p>
      ${i.state === 'ready' && i.blank ? `<p class="archive-gap">${N('blank.'+i.unit, i.blank, {total:i.size})}</p>` : ''}
      ${i.lost.length ? `<p class="archive-gap">${N('lost', i.lost.length)}</p>` : ''}
      ${i.cut ? `<p class="archive-gap">${T('cut.'+i.unit, {n:i.size})}</p>` : ''}
      ${i.sessionTitle ? `<p class="muted">${T('filedUnder', {title:esc(i.sessionTitle)})}</p>` : ''}
      <div class="actions">
        ${i.bytes ? `<a class="text-link" href="/api/teacher/archive/${esc(i.id)}/file" ${i.inline ? 'target="_blank" rel="noopener"' : 'download'}>${icon(i.inline ? 'arrowUp' : 'download', 16)}${T('open')}</a>` : ''}
        ${i.state === 'failed' && i.kind === 'document' ? `<button class="text-link" data-again>${icon('replay', 16)}${T('readAgain')}</button>` : ''}
        <button class="text-link remove" data-remove>${T('remove')}</button></div>
      ${wordless ? `<details class="words" ${i.state === 'kept' || i.state === 'failed' ? 'open' : ''}><summary>${T('words')}<small>${T('wordsNone')}</small></summary>
        <form class="stack captions"><label>${T('captionsFile')}<input type="file" name="file" accept=".vtt,.srt,text/vtt" required></label>
          <small>${T('captionsHelp')}</small><div class="errors"></div><button class="button soft" type="submit">${T('captionsAdd')}</button></form>
        ${i.cost ? `<form class="stack transcribe"><p>${T('transcribeOffer', {minutes:i.cost.minutes, price:rupees(i.cost.rupees)})}</p>
          <small>${T('transcribeHelp', {left:listing.transcribe.minutes})}</small>
          <div class="errors"></div><button class="button soft" type="submit">${T('transcribe')}</button></form>`
          : `<p class="muted">${T(listing.transcribe.on ? 'transcribeNone' : 'transcribeOff')}</p>`}</details>` : ''}
      ${i.passages ? `<details class="read"><summary>${T('whatWasRead')}<small>${N('passages', i.passages)}</small></summary><div class="archive-read" aria-live="polite"></div></details>` : ''}
      ${busyStates.includes(i.state) ? '' : `<details class="filing"><summary>${T('filing')}</summary>
        <form class="stack"><label>${T('title')}<input name="title" required maxlength="120" value="${esc(i.title)}"></label>
          <label>${T('course')}<select name="course">${courses.map(c => `<option value="${esc(c.id)}" ${c.id === i.course ? 'selected' : ''}>${courseTitle(c)}</option>`).join('')}</select></label>
          <label>${T('class')}<select name="session">${options(i.course, i.session)}</select></label>
          <div class="errors"></div><button class="button soft" type="submit">${T('save')}</button></form></details>`}
    </article>`
  }

  function draw() {
    const used = listing.limits
    main.innerHTML = `<div class="title"><h1>${T('heading')}</h1><p>${T('lead')}</p></div>
      <div class="grid live archive"><section class="panel"><div class="between"><h2>${T('listed')}</h2>
          <span class="muted archive-used">${T('used', {used:mb(used.usedBytes), total:mb(used.totalBytes)})}</span></div>
        <div id="items">${listing.items.map(row).join('') || `<p class="muted">${T('empty')}</p>`}</div></section>
      <form id="add" class="panel stack" novalidate><h2>${T('add')}</h2>
        <label>${T('file')}<input type="file" name="file" required
          accept="${[...kinds.recording, ...kinds.document].map(x => '.'+x).join(',')}"></label>
        <small>${T('fileHelp', {size:mb(used.fileBytes)})}</small>
        <label>${T('title')}<input name="title" required maxlength="120"></label>
        <label>${T('course')}<select name="course" required>${courses.map(c => `<option value="${esc(c.id)}">${courseTitle(c)}</option>`).join('')}</select></label>
        <label>${T('class')}<select name="session">${options(courses[0]?.id)}</select></label>
        <label class="with-captions" hidden>${T('captionsFile')}<input type="file" name="captions" accept=".vtt,.srt,text/vtt"></label>
        <small class="with-captions" hidden>${T(listing.transcribe.on ? 'captionsOrTranscribe' : 'captionsHelp')}</small>
        <div class="archive-progress" hidden><progress max="100" value="0" aria-label="${T('uploading')}"></progress><span role="status"></span></div>
        <div class="errors"></div><button class="button primary" type="submit">${T('addButton')}</button></form></div>`
    for (const article of $$('#items article', main)) bind(article)
    bindAdd()
    watch()
  }

  // Redraws one item when the server's account of it changes, and keeps what the teacher has open.
  function refresh(fresh) {
    listing = fresh
    $('.archive-used', main).textContent = T('used', {used:mb(fresh.limits.usedBytes), total:mb(fresh.limits.totalBytes)})
    const box = $('#items', main), seen = new Set()
    for (const i of fresh.items) {
      seen.add(i.id)
      const old = $(`article[data-item="${i.id}"]`, box), mark = JSON.stringify(i)
      if (old?.dataset.mark === mark) continue
      const open = old ? $$('details[open]', old).map(d => d.className) : []
      const holder = document.createElement('div')
      holder.innerHTML = row(i)
      const next = holder.firstElementChild
      next.dataset.mark = mark
      // A form the teacher is filling in is left alone until the item stops changing.
      if (old && old.contains(document.activeElement) && i.state === old.dataset.state) continue
      for (const d of $$('details', next)) if (open.includes(d.className)) d.open = true
      if (old) old.replaceWith(next); else { if (!$('article', box)) box.replaceChildren(); box.prepend(next) }
      bind(next)
    }
    for (const gone of $$('article', box)) if (!seen.has(gone.dataset.item)) gone.remove()
    if (!$('article', box)) box.innerHTML = `<p class="muted">${T('empty')}</p>`
  }

  // While something is being read or transcribed, ask how it is going.
  function watch() {
    clearTimeout(timer)
    if (!listing.items.some(i => busyStates.includes(i.state))) return
    timer = setTimeout(async () => {
      if (!live()) return
      try {
        const fresh = await teacher('archive')
        if (!live()) return
        refresh(fresh)
      } catch { /* the next turn asks again */ }
      watch()
    }, 1200)
  }

  const item = id => listing.items.find(i => i.id === id)
  const put = async (path, body, type) => {
    const response = await fetch('/api/teacher/archive/'+path, {method:'PUT', body, headers:{'Content-Type':type}})
    const data = await response.json().catch(() => ({}))
    if (!response.ok) throw failure(response.status, data)
    return data
  }
  // A refusal in the page's words: the server names the reason, the page knows how to say it.
  const failure = (status, data) => {
    const key = 'staff.error.'+data.code
    return Object.assign(new Error(t(key) !== key ? t(key, data) : data.error || t('staff.saveError')), {status, code:data.code, known:t(key) !== key})
  }
  const said = error => error.known ? error.message : t(error.status ? 'staff.saveError' : 'staff.offline')

  function bind(article) {
    const id = article.dataset.item
    article.dataset.mark ??= JSON.stringify(item(id))
    const remove = $('[data-remove]', article)
    // Deleting asks once more in place.
    remove.onclick = async () => {
      if (!remove.dataset.sure) {
        remove.dataset.sure = '1'
        remove.classList.add('danger-text')
        remove.textContent = T('removeSure')
        remove.onblur = () => { delete remove.dataset.sure; remove.classList.remove('danger-text'); remove.textContent = T('remove') }
        return
      }
      remove.onblur = null
      remove.disabled = true
      try {
        const fresh = await teacher('archive/'+id, undefined, {method:'DELETE'})
        if (!live()) return
        refresh(fresh)
        toast(T('removed'))
        ;($('#items h3', main) || $('#add [name=file]', main)).focus({preventScroll:true})
      } catch (error) {
        if (error.status === 403) return
        remove.disabled = false
        toast(said(error))
      }
    }
    const again = $('[data-again]', article)
    if (again) again.onclick = async () => {
      again.disabled = true
      try { await teacher(`archive/${id}/read`, {}); refresh(await teacher('archive')); watch() } catch (error) { again.disabled = false; toast(said(error)) }
    }
    const captions = $('form.captions', article)
    if (captions) captions.onsubmit = ev => {
      ev.preventDefault()
      submit(captions, 'saving', async () => {
        const file = captions.elements.file.files[0]
        if (!file) return
        await put(`${id}/captions`, file, 'text/vtt')
        if (!live()) return
        refresh(await teacher('archive'))
        toast(T('captionsAdded'))
      }, said)
    }
    const transcribe = $('form.transcribe', article)
    if (transcribe) transcribe.onsubmit = ev => {
      ev.preventDefault()
      submit(transcribe, 'saving', async () => {
        await teacher(`archive/${id}/transcribe`, {})
        if (!live()) return
        refresh(await teacher('archive'))
        watch()
      }, said)
    }
    const filing = $('.filing form', article)
    if (filing) {
      filing.elements.course.onchange = () => { filing.elements.session.innerHTML = options(filing.elements.course.value) }
      filing.onsubmit = ev => {
        ev.preventDefault()
        submit(filing, 'saving', async ({title, course, session}) => {
          await teacher('archive/'+id, {title, course, session:session || null})
          if (!live()) return
          article.dataset.mark = ''
          $('.filing', article).open = false
          refresh(await teacher('archive'))
          toast(T('saved'))
        }, said)
      }
    }
    const read = $('details.read', article)
    if (read) read.ontoggle = async () => {
      const box = $('.archive-read', read)
      if (!read.open || box.dataset.for === article.dataset.mark) return
      box.dataset.for = article.dataset.mark
      box.innerHTML = `<p class="muted">${T('reading')}</p>`
      try {
        const {item:i, parts} = await teacher('archive/'+id)
        box.innerHTML = `<ol class="archive-parts" tabindex="0" aria-label="${T('whatWasRead')}" lang="${esc(i.lang || 'en')}">${parts.slice(0, 40).map(p =>
          `<li><b>${esc(place(i.unit, p.place))}</b><span>${esc(p.text)}</span></li>`).join('')}</ol>
          ${parts.length > 40 ? `<p class="muted">${T('more', {n:parts.length - 40})}</p>` : ''}`
      } catch (error) { box.dataset.for = ''; box.innerHTML = problem(esc(said(error))) }
    }
  }

  function bindAdd() {
    const form = $('#add', main), {file, title, course, session, captions} = form.elements
    const progress = $('.archive-progress', form), bar = $('progress', progress), note = $('span', progress)
    const withCaptions = on => $$('.with-captions', form).forEach(node => { node.hidden = !on })
    file.onchange = () => {
      const chosen = file.files[0]
      withCaptions(chosen && kindOf(chosen.name) === 'recording')
      // The file's own name is a first title. The teacher can change it.
      if (chosen && !title.value.trim()) title.value = chosen.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim().slice(0, 120)
    }
    course.onchange = () => { session.innerHTML = options(course.value) }
    form.onsubmit = ev => {
      ev.preventDefault()
      submit(form, 'uploading', async () => {
        const chosen = file.files[0], complain = message => { $('.errors', form).innerHTML = problem(esc(message)) }
        if (!chosen) return complain(T('chooseFile'))
        if (!kindOf(chosen.name)) return complain(t('staff.error.archive_type'))
        if (!chosen.size) return complain(t('staff.error.archive_empty'))
        if (chosen.size > listing.limits.fileBytes) return complain(t('staff.error.archive_large'))
        if (!title.value.trim()) { title.focus(); return complain(t('staff.error.archive_title')) }
        const made = await teacher('archive', {course:course.value, title:title.value, name:chosen.name, size:chosen.size, session:session.value || null})
        progress.hidden = false
        try {
          await new Promise((done, fail) => {
            const sending = new XMLHttpRequest()
            sending.open('PUT', `/api/teacher/archive/${made.id}/file`)
            sending.setRequestHeader('Content-Type', 'application/octet-stream')
            sending.upload.onprogress = e => {
              if (!e.lengthComputable) return
              bar.value = Math.round(100*e.loaded/e.total)
              note.textContent = T('sent', {n:bar.value})
            }
            sending.onload = () => {
              let data = {}
              try { data = JSON.parse(sending.responseText) } catch { /* not an answer from Orbit */ }
              if (sending.status >= 200 && sending.status < 300) done(data); else fail(failure(sending.status, data))
            }
            sending.onerror = () => fail(Object.assign(new Error(t('staff.offline')), {status:0}))
            sending.send(chosen)
          })
          const words = captions.files[0]
          if (words && kindOf(chosen.name) === 'recording') {
            // The recording is in. A captions file that is refused is said, and can be added again from the item.
            try { await put(`${made.id}/captions`, words, 'text/vtt') } catch (error) { toast(said(error)) }
          }
        } finally {
          progress.hidden = true
          bar.value = 0
          note.textContent = ''
        }
        if (!live()) return
        form.reset()
        withCaptions(false)
        session.innerHTML = options(course.value)
        refresh(await teacher('archive'))
        watch()
        toast(T('added'))
        $(`article[data-item="${made.id}"] h3`, main)?.focus({preventScroll:true})
      }, said)
    }
  }

  draw()
}
