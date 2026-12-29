// The class archive, for a trainee: the recordings and documents a trainer added to their courses.
// The list searches inside them. An item opens beside its own words: a recording plays next to its
// transcript, a document is read page by page, and Ask answers from the place that is open.
import { $, $$, api, duration, escape as e, icon, place, time } from './shared.js'
import { mountAsk } from './ask.js'
import { listener } from './voice.js'
import { locale, t, tn } from './i18n.js'

const size = bytes => bytes >= 1e6 ? t('unit.mb', {n:(bytes/1e6).toFixed(bytes >= 1e7 ? 0 : 1)}) : t('unit.kb', {n:Math.max(1, Math.round(bytes/1e3))})
const added = item => new Date(item.created*1000).toLocaleDateString(locale(), {day:'numeric', month:'short', year:'numeric'})
const glyph = item => item.kind === 'recording' ? 'play' : 'file'
// "Recording · 2 min 16 sec" or "PDF · 4 pages".
const about = item => [item.kind === 'recording' ? t('archive.recording') : `<span lang="en">${e(item.ext.toUpperCase())}</span>`,
  item.kind === 'recording' ? item.size && duration(item.size) : item.size && tn('archive.count.'+item.unit, item.size)].filter(Boolean).join(' · ')

// The words a search matched, marked in a passage.
function marked(text, marks) {
  const set = new Set(marks)
  return e(text).replace(/[\p{L}\p{M}\p{N}]+/gu, word => set.has(word.toLowerCase()) ? `<mark>${word}</mark>` : word)
}
// The sentences of a passage that hold the most of what was searched for, at most about 300 characters.
// marks are the passage's own words that matched, as the server found them.
function snippet(text, marks) {
  const hits = s => marks.filter(word => s.toLowerCase().includes(word)).length
  const lines = text.split(/(?<=[.!?।])\s+|\n+/).filter(Boolean)
  // A heading is not what the passage says. It is left out unless it holds a word that was searched for.
  const said = lines.filter(s => /[.!?।:]$/.test(s) || hits(s))
  const sentences = said.length ? said : lines
  let best = 0
  sentences.forEach((s, i) => { if (hits(s) > hits(sentences[best])) best = i })
  let out = sentences[best], next = best + 1
  while (next < sentences.length && out.length + sentences[next].length < 300) out += ' ' + sentences[next++]
  return (best > 0 ? '… ' : '') + out + (next < sentences.length ? ' …' : '')
}

const row = item => `<li><a class="archive-item" href="#archive/${e(item.id)}">
  <span class="archive-kind ${item.kind}">${icon(glyph(item), 20)}</span>
  <span class="archive-name"><b>${e(item.title)}</b>
    <small>${about(item)}${item.sessionTitle ? ` · ${t('archive.fromClass', {title:e(item.sessionTitle)})}` : ''} · ${t('archive.added', {date:added(item)})}</small></span>
  ${item.searchable ? '' : `<span class="chip neutral">${t(item.kind === 'recording' ? 'archive.noTranscript' : 'archive.noText')}</span>`}</a></li>`

// The list of everything this trainee can open, with a search inside it.
export function mountArchiveList(main, state) {
  const control = new AbortController(), {signal} = control
  let items = [], scope = null, asked = 0
  main.innerHTML = `<section class="page-lead"><h1>${t('archive.title')}</h1><p>${t('archive.lead')}</p></section>
    <form class="archive-search" role="search">
      <label class="search-input">${icon('search', 18)}<span class="visually-hidden">${t('archive.searchLabel')}</span>
        <input type="search" name="q" maxlength="200" placeholder="${t('archive.searchHint')}" autocomplete="off" enterkeyhint="search"></label>
      <button class="button primary">${t('archive.search')}</button></form>
    <div class="archive-scope" role="group" aria-label="${t('archive.scope')}"></div>
    <p class="search-status" role="status"></p>
    <section class="archive-hits" hidden aria-label="${t('archive.results')}"></section>
    <div class="archive-shelf"><p class="loading" role="status">${t('archive.loading')}</p></div>`
  const box = $('input[type=search]', main), status = $('.search-status', main)
  const hitsNode = $('.archive-hits', main), shelf = $('.archive-shelf', main)

  function drawShelf() {
    const courses = state.courses.filter(c => c.enrolled && items.some(i => i.course === c.id))
    $('.archive-scope', main).innerHTML = courses.length > 1 ? [[null, t('archive.allCourses')], ...courses.map(c => [c.id, e(c.title)])].map(([id, label]) =>
      `<button class="choice" data-scope="${id ?? ''}" aria-pressed="${scope === id}">${label}</button>`).join('') : ''
    const shown = courses.filter(c => !scope || c.id === scope)
    shelf.innerHTML = shown.length ? shown.map(c => `<section class="panel archive-course"><h2>${e(c.title)}</h2>
      <ul>${items.filter(i => i.course === c.id).map(row).join('')}</ul></section>`).join('')
      : `<section class="panel archive-empty"><h2>${t('archive.empty.title')}</h2><p>${t('archive.empty.text')}</p>
          <a class="button soft" href="#courses">${t('nav.courses')}</a></section>`
  }

  async function search() {
    const q = box.value.trim(), mine = ++asked
    if (q.length < 2) { hitsNode.hidden = true; hitsNode.innerHTML = ''; shelf.hidden = false; status.textContent = ''; return }
    status.textContent = t('archive.searching')
    let found
    try {
      found = await api('archive/find', {q, ...(scope ? {course:scope} : {})}, {signal})
    } catch (err) {
      if (!signal.aborted && mine === asked) status.textContent = err.message
      return
    }
    if (mine !== asked || signal.aborted) return
    shelf.hidden = true
    hitsNode.hidden = false
    status.textContent = found.hits.length ? tn('archive.found', found.hits.length) : t('archive.nothing')
    hitsNode.innerHTML = found.hits.length ? `<ol>${found.hits.map(h => `<li><a class="archive-hit panel" href="#archive/${e(h.item.id)}/${h.item.unit === 'time' ? Math.floor(h.place) : h.place}">
        <span class="archive-kind ${h.item.kind}">${icon(glyph(h.item), 20)}</span>
        <span class="archive-name"><b>${e(h.item.title)} · ${e(place(h.item.unit, h.place))}</b>
          <small>${e(h.item.courseTitle)}${h.marks.length ? '' : ` · ${t('archive.byMeaning')}`}</small>
          <span class="archive-snippet" lang="${e(h.item.lang || 'en')}">${marked(snippet(h.text, h.marks), h.marks)}</span></span></a></li>`).join('')}</ol>
        <button class="text-link" data-clear>${t('archive.clear')}</button>`
      : `<div class="panel archive-empty"><h2>${t('archive.nothing')}</h2><p>${t('archive.nothing.text')}</p>
          <button class="text-link" data-clear>${t('archive.clear')}</button></div>`
  }

  $('form', main).addEventListener('submit', ev => { ev.preventDefault(); search() }, {signal})
  box.addEventListener('input', () => { if (!box.value.trim()) search() }, {signal})
  main.addEventListener('click', ev => {
    const b = ev.target.closest('button')
    if (!b) return
    if ('scope' in b.dataset) { scope = b.dataset.scope || null; drawShelf(); if (box.value.trim().length >= 2) search() }
    if ('clear' in b.dataset) { box.value = ''; search(); box.focus() }
  }, {signal})

  api('archive', undefined, {signal}).then(found => { items = found.items; drawShelf() })
    .catch(err => { if (!signal.aborted) shelf.innerHTML = `<p role="alert">${e(err.message)}</p>` })
  return {dispose: async () => control.abort()}
}

// A page's lines as they were read. A short line with no full stop is a heading when it opens the page or
// leads into a sentence. On a slide only the first line is: bullets are short and unpunctuated too.
function laid(lines, ext) {
  const heading = (line, next, i) => line.length <= 70 && !/[.?!:;,।]$/.test(line) && /\p{L}/u.test(line)
    && (i === 0 || ext !== 'pptx' && next !== undefined && (next.length > 70 || /[.?!।]$/.test(next)))
  return lines.map((line, i) => heading(line, lines[i + 1], i) ? `<h3>${e(line)}</h3>` : `<p>${e(line)}</p>`).join('')
}

// One item, open. where is the page or the second the link named, if it named one.
export function mountArchiveItem(main, state, id, where) {
  const control = new AbortController(), {signal} = control
  // The page or the second that is open, once the item has loaded. A redraw in another language comes back to it.
  let reached = () => null
  main.innerHTML = `<p class="loading" role="status">${t('archive.loading')}</p>`
  api('archive/'+encodeURIComponent(id), undefined, {signal}).then(found => { if (!signal.aborted) open(found) })
    .catch(err => {
      if (signal.aborted) return
      main.innerHTML = `<section class="page-lead"><h1>${t('archive.gone.title')}</h1><p>${e(err.status === 404 ? t('archive.gone.text') : err.message)}</p>
        <a class="button primary" href="#archive">${t('archive.back')}</a></section>`
    })

  function open({item, parts, captions}) {
    const course = state.courses.find(c => c.id === item.course)
    const recorded = item.kind === 'recording'
    const file = `/archive/${encodeURIComponent(item.id)}/file`
    const speaker = listener(signal)
    document.title = t('app.pageTitle', {page:item.title})
    // Pages of a document, each with its passages. A recording's passages are its transcript.
    // A page or slide with no passage is a scan or a picture: it still has its place, and says so.
    const numbered = ['page', 'slide'].includes(item.unit) && item.searchable
    const places = recorded ? [] : numbered ? Array.from({length:Math.max(1, item.size || 1)}, (_, i) => i + 1) : [...new Set(parts.map(p => p.place))]
    const pages = places.map(n => ({n, parts:parts.filter(p => p.place === n), lost:item.lost.includes(n)}))
    // A file nothing was read from (a scan, a picture) has no pages to turn here. It has its note and its original.
    const turning = pages.length > 0
    const last = recorded ? item.size : Math.max(1, item.size || 1)
    const source = item.words === 'captions' ? 'archive.words.captions' : item.words === 'speech' ? 'archive.words.speech' : 'archive.words.none'
    const tabs = [recorded ? 'transcript' : 'pages', 'ask']
    main.innerHTML = `<div class="watch-top"><a class="back" href="#archive">${icon('back', 16)}${t('archive.title')}</a></div>
      <div class="lesson-head"><p>${e(item.courseTitle)}${item.sessionTitle ? ` · ${t('archive.fromClass', {title:e(item.sessionTitle)})}` : ''} · ${t('archive.added', {date:added(item)})}</p>
        <h1>${e(item.title)}</h1></div>
      <div class="studio archive-view ${item.kind}">
        <article class="screen">${recorded ? `
          <div class="archive-stage ${item.video ? 'video' : 'sound'}">${item.video
            ? `<video controls playsinline preload="metadata" src="${file}">${captions
                ? `<track kind="captions" src="/archive/${encodeURIComponent(item.id)}/captions.vtt" srclang="${e(item.lang || 'en')}" label="${t('archive.captions')}" default>` : ''}</video>`
            : `<div class="archive-plate">${icon('volume', 40)}<b>${e(item.title)}</b></div><audio controls preload="metadata" src="${file}"></audio>`}</div>` : `
          <div class="archive-doc panel">
            <div class="archive-bar">${turning ? `<button class="icon-button" data-turn="-1" aria-label="${t('archive.previous.'+item.unit)}">${icon('back', 18)}</button>
              <span class="archive-at" aria-live="polite"></span>
              <button class="icon-button" data-turn="1" aria-label="${t('archive.next.'+item.unit)}">${icon('arrow', 18)}</button>` : ''}
              <a class="button soft" data-original href="${file}" ${item.inline ? 'target="_blank" rel="noopener"' : 'download'}>${icon(item.inline ? 'arrowUp' : 'download', 16)}${t(item.inline ? 'archive.original' : 'archive.download')}</a></div>
            ${item.searchable ? '' : `<p class="hint archive-plain">${t('archive.noText.text')}</p>`}
            ${item.cut ? `<p class="hint archive-plain archive-cut">${t('archive.cut.'+item.unit, {n:item.size})}</p>` : ''}
            <div class="archive-pages" lang="${e(item.lang || 'en')}">${pages.map(page => `<section data-page="${page.n}" tabindex="-1">
              <h2>${e(place(item.unit, page.n))}</h2>${page.lost ? `<p class="archive-left" lang="${locale()}">${t('archive.page.lost')}</p>` : ''}${
                page.parts.length ? laid(page.parts.flatMap(p => p.text.split('\n')), item.ext)
                  : page.lost ? '' : `<p class="archive-left" lang="${locale()}">${t('archive.page.blank.'+item.unit)}</p>`}</section>`).join('')}</div></div>`}
          <div class="lesson-foot"><div class="foot-meta"><span class="watch-stats">${about(item)} · ${size(item.bytes)}</span>
            ${recorded ? `<a class="text-link" href="${file}" download>${t('archive.download')}</a>` : ''}</div></div>
        </article>
        <aside class="side panel" aria-label="${t('player.tools')}">
          <div class="tabs" role="tablist" aria-label="${t('player.tabs')}">${tabs.map((name, i) =>
            `<button role="tab" id="tab-${name}" aria-selected="${!i}" tabindex="${i ? -1 : 0}" aria-controls="pane-${name}" data-tab="${name}">${t('archive.tab.'+name)}</button>`).join('')}</div>
          <section class="tab-panel" role="tabpanel" id="pane-${tabs[0]}" aria-labelledby="tab-${tabs[0]}">
            <div class="row-between"><h2>${t('archive.tab.'+tabs[0])}</h2></div>
            ${recorded ? `<p class="helper">${t(source)}</p>` : ''}
            ${parts.length ? `<form class="archive-within" role="search"><label class="search-input">${icon('search', 16)}
                <span class="visually-hidden">${t('archive.within.'+item.kind)}</span>
                <input type="search" maxlength="200" placeholder="${t('archive.within.'+item.kind)}" autocomplete="off" enterkeyhint="search"></label></form>
              <p class="search-status" role="status"></p><ol class="transcript-lines archive-found" hidden></ol>` : ''}
            ${recorded || turning ? '' : `<p class="helper">${t('archive.page.none')}</p>`}
            <ol class="transcript-lines archive-lines" ${recorded ? `lang="${e(item.lang || 'en')}"` : ''} ${recorded || turning ? '' : 'hidden'}>${recorded
              ? parts.map(p => `<li><button data-jump="${p.place}" data-part="${p.n}"><time>${time(p.place)}</time><span>${e(p.text)}</span></button></li>`).join('')
              : pages.map(page => `<li><button data-jump="${page.n}" data-part="${page.n}"><time>${e(place(item.unit, page.n))}</time>
                  <span ${page.parts.length ? '' : `class="muted" lang="${locale()}"`}>${page.parts.length ? e(page.parts[0].text.split('\n')[0].slice(0, 90)) : t('archive.page.none')}</span></button></li>`).join('')}</ol>
          </section>
          <section class="tab-panel" role="tabpanel" id="pane-ask" aria-labelledby="tab-ask" hidden></section>
        </aside></div>`

    const media = $('video,audio', main)
    let page = pages[0]?.n ?? 1, held = null, settled = true
    const sections = $$('[data-page]', main)

    function tab(name, focus = false) {
      $$('[data-tab]', main).forEach(b => {
        const on = b.dataset.tab === name
        b.setAttribute('aria-selected', String(on))
        b.tabIndex = on ? 0 : -1
        $('#pane-'+b.dataset.tab, main).hidden = !on
      })
      if (focus) $(`[data-tab="${name}"]`, main).focus()
    }

    // The place that is open: the second playing, or the page at the top of the reading column.
    function current(n) {
      const lines = $$('.archive-lines [data-part]', main)
      let on = null
      if (recorded) { for (const p of parts) if (p.place <= n + .05) on = p.n }
      else on = n
      for (const b of lines) {
        const is = Number(b.dataset.part) === on
        if (is !== (b.getAttribute('aria-current') === 'true')) {
          b.setAttribute('aria-current', String(is))
          if (is && recorded && !$('#pane-transcript', main).hidden) b.scrollIntoView({block:'nearest'})
        }
      }
      if (!recorded && turning) {
        page = n
        $('.archive-at', main).textContent = t('archive.of.'+item.unit, {n:pages.findIndex(p => p.n === n) + 1, total:pages.length})
        $('[data-turn="-1"]', main).disabled = n === pages[0]?.n
        $('[data-turn="1"]', main).disabled = n === pages[pages.length - 1]?.n
        const original = $('[data-original]', main)
        if (item.ext === 'pdf') original.href = `${file}#page=${n}`
      }
    }

    function jump(n, play = false) {
      if (recorded) {
        media.currentTime = Math.max(0, Math.min(n, (item.size || n) - .1))
        current(n)
        if (play) media.play().catch(() => {})
        return
      }
      const target = sections.find(s => Number(s.dataset.page) === Number(n)) ?? sections[0]
      if (!target) return
      target.scrollIntoView({block:'start'})
      target.focus({preventScroll:true})
      held = scrollY
      settled = matchMedia('(prefers-reduced-motion: reduce)').matches
      current(Number(target.dataset.page))
    }

    if (recorded) {
      media.addEventListener('timeupdate', () => current(media.currentTime), {signal})
      media.addEventListener('play', () => speaker.stop(), {signal})
    } else if (sections.length) {
      // The page being read is the one under the bar. At the foot of the document it is the last page, which a
      // short last page could otherwise never become. A page that was asked for stays the open one until the
      // reader scrolls away from where that put them.
      let queued = 0
      const reading = () => {
        queued = 0
        if (held !== null) {
          if (Math.abs(scrollY - held) < 8) return
          held = null
        }
        const line = $('.archive-bar', main).getBoundingClientRect().bottom + 24
        const foot = innerHeight + scrollY >= document.documentElement.scrollHeight - 2
        const top = foot ? sections[sections.length - 1] : sections.filter(s => s.getBoundingClientRect().top <= line).pop() ?? sections[0]
        if (Number(top.dataset.page) !== page) current(Number(top.dataset.page))
      }
      addEventListener('scroll', () => { queued ||= requestAnimationFrame(reading) }, {signal, passive:true})
      addEventListener('scrollend', () => { if (held !== null && !settled) { held = scrollY; settled = true } }, {signal, passive:true})
    }

    // Find inside this item: the server ranks its passages, and the list shows where each one is.
    const within = $('.archive-within input', main), found = $('.archive-found', main), lines = $('.archive-lines', main)
    let asked = 0
    async function find() {
      const q = within.value.trim(), mine = ++asked, note = $('.tab-panel .search-status', main)
      if (q.length < 2) { found.hidden = true; lines.hidden = false; note.textContent = ''; return }
      let hits
      try { hits = (await api('archive/find', {q, item:item.id}, {signal})).hits } catch (err) {
        if (!signal.aborted && mine === asked) note.textContent = err.message
        return
      }
      if (mine !== asked || signal.aborted) return
      note.textContent = hits.length ? tn('archive.found', hits.length) : t('archive.nothing')
      lines.hidden = Boolean(hits.length)
      found.hidden = !hits.length
      found.innerHTML = hits.map(h => `<li><button data-jump="${h.place}" data-play><time>${e(place(item.unit, h.place))}</time>
        <span>${h.marks.length ? '' : `<small>${t('archive.byMeaning')}</small> `}${marked(snippet(h.text, h.marks), h.marks)}</span></button></li>`).join('')
    }
    $('.archive-within', main)?.addEventListener('submit', ev => { ev.preventDefault(); find() }, {signal})
    within?.addEventListener('input', () => { if (!within.value.trim()) find() }, {signal})

    main.addEventListener('click', ev => {
      const b = ev.target.closest('button')
      if (!b || b.disabled) return
      if ('tab' in b.dataset) tab(b.dataset.tab)
      if ('jump' in b.dataset) jump(Number(b.dataset.jump), recorded && (b.closest('.transcript-lines') !== null))
      if ('turn' in b.dataset) {
        const next = pages[pages.findIndex(p => p.n === page) + Number(b.dataset.turn)]
        if (next) jump(next.n)
      }
    }, {signal})
    $('.tabs', main).addEventListener('keydown', ev => {
      const at = tabs.indexOf(ev.target.dataset.tab), to = {ArrowRight:at + 1, ArrowLeft:at - 1, Home:0, End:tabs.length - 1}[ev.key]
      if (at < 0 || to === undefined) return
      ev.preventDefault()
      tab(tabs[(to + tabs.length) % tabs.length], true)
    }, {signal})

    // Ask, beside this item: the server gives the tutor the passages around the open place.
    const at = () => recorded ? Math.min(media.currentTime || 0, last) : page
    // The start is 0, so a document still on its first page is not scrolled down to that page's heading.
    reached = () => recorded || page !== pages[0]?.n ? at() : 0
    mountAsk($('#pane-ask', main), {
      id:null, item:item.id, course, external:!item.video, signal, state, video:media, speaker, at,
      pausedAt: () => { if (recorded) media.pause(); return at() },
      open: () => tab('ask'),
      starters: () => ({mark:item.id, list:['key', 'summary', 'test'].map(name => t(`archive.starter.${item.kind}.${name}`, {title:item.title}))}),
    })

    if (recorded) current(0)
    else current(page)
    // A link names a whole second. The passage that starts inside that second is the one it means.
    const named = Number(where)
    const wanted = recorded ? parts.find(p => p.place >= named && p.place < named + 1)?.place ?? named : named
    if (where != null && Number.isFinite(wanted) && wanted > 0) {
      if (recorded) media.addEventListener('loadedmetadata', () => jump(wanted), {signal, once:true})
      else requestAnimationFrame(() => jump(wanted))
      if (recorded && media.readyState >= 1) jump(wanted)
    }
  }
  return {dispose: async () => control.abort(), time: () => reached()}
}
