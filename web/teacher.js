import { $, $$, api, escape as esc, icon, time, toast } from './shared.js'
import { lang, setLang, t, tn, locale } from './i18n.js'
import { watchUrl } from './youtube.js'
import { archivePage } from './teacher-archive.js'
import en from './strings/en.js'
import hi from './strings/hi.js'
import teacherEn from './strings/teacher.en.js'
import teacherHi from './strings/teacher.hi.js'

Object.assign(en, teacherEn)
Object.assign(hi, teacherHi)
const T = (key, vars) => t('staff.' + key, vars)
const N = (key, n, vars) => tn('staff.' + key, n, vars)
const main = $('main')
const languages = {en:'English', hi:'हिन्दी'}
const providers = {zoom:'Zoom', meet:'Google Meet', teams:'Microsoft Teams'}
const storeKey = 'orbit.staff.language'
setLang(localStorage.getItem(storeKey) === 'hi' ? 'hi' : 'en')

const dash = '<span class="muted">—</span>'
const arrow = icon('arrow',16)
const mark = `<span class="brand" lang="en"><svg width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">
  <circle cx="16" cy="16" r="8" stroke="currentColor" stroke-width="3.5"/>
  <ellipse cx="16" cy="16" rx="14.5" ry="5.5" transform="rotate(-28 16 16)" stroke="currentColor" stroke-width="1.6"/>
  <circle cx="27.6" cy="8.6" r="2.6" fill="var(--c-data)"/></svg>Orbit</span>`
const letters = 'ABC'
const letter = index => `<span lang="en">${letters[index]}</span>`
const nameOf = s => `<b lang="${/[\u0900-\u097f]/.test(s.name) ? 'hi' : 'en'}">${esc(s.name)}</b>`
const avatar = s => `<span aria-hidden="true" class="avatar ${s.id}">${esc([...s.name][0])}</span>`
const language = code => `<span lang="${code}">${languages[code]}</span>`
const small = key => `<span class="compact-label">${T(key)} </span>`
const back = () => `<a class="back" href="#overview">${icon('back',16)}${T('overview')}</a>`
const count = (n,total) => T('of',{n,total})
const score = ({passed,total}) => count(passed,total)
const when = (value,weekday=false) => value ? new Date(value).toLocaleString(locale(), {
  weekday:weekday ? 'short' : undefined, day:'numeric', month:'short', hour:'2-digit', minute:'2-digit', hour12:false,
}) : dash
const range = ch => T('range',{start:time(ch.start),end:time(ch.end)})
const label = (key, fallback) => teacherEn['staff.'+key] ? T(key) : esc(fallback)
const courseTitle = c => label('course.'+c.id, c.title)
const lessonTitle = l => label('lesson.'+l.id, l.title)
const topicTitle = r => label('topic.'+r.lesson+'.'+r.topic, r.title || r.chapterTitle)
const lessonPath = id => '#questions/' + encodeURIComponent(id)
const reviewPath = (r, kind='quiz') => lessonPath(r.lesson) + '/' + encodeURIComponent(r.lesson+'.'+r.topic+'.'+kind)
// A refused staff request means the session has ended, here or in another tab.
// The page drops what it shows and asks for the code again.
async function teacher(path, body, options) {
  try { return await api('teacher/'+path, body, options) }
  catch (error) {
    if (error.status===403 && path!=='enter') closeStaffView(true)
    throw error
  }
}
const motion = ch => `<span class="range">${range(ch)}</span>`
const strip = (chapters,index) => `<span aria-hidden="true" class="strip">${chapters.map((ch,i) =>
  `<i style="flex:${ch.end-ch.start}" class="${i===index?'cited':''}"></i>`).join('')}</span>`
const problem = message => `<p role="alert" class="error">${icon('close',16)}${message}</p>`
const retry = () => problem(T('offline')) + `<button class="text-link" data-retry>${T('retry')}</button>`
const skeleton = '<span class="skeleton" aria-hidden="true"></span>'
const panelBars = n => `<div class="panel stack">${skeleton.repeat(n)}</div>`
let roster, courses, lessons, generation = 0
// Which providers make a real meeting on this server. Read with the live classes page.
let connected = {}
const reports = new Map()
const student = id => roster.students.find(s=>s.id===id)
// Answers can outlive a lesson that has left the catalogue. Those rows are left out.
const inCatalogue = r => lessons.get(r.lesson)?.chapters[r.topic]

function chip(key) {
  const [style,glyph] = ({
    approved:['pass','check'], passed:['pass','check'], watched:['pass','check'], correct:['pass','check'],
    rejected:['fail','close'], revisit:['warn','replay'], simulated:['warn','info'], simulatedStudent:['warn','info'],
    real:['pass','check'], connected:['pass','check'], notConnected:['','info'],
    draft:['warn','clock'], missingQuote:['warn','warning'], started:['','clock'], edited:['','pen'],
  })[key] || ['', 'info']
  return `<span class="chip ${style}">${icon(glyph,14)}${T(key)}</span>`
}

function header(page) {
  const current = ['questions','live','archive'].includes(page) ? page : 'overview'
  $('.skip').textContent = T('skip')
  const toggle = `<div class="seg languages" role="group" aria-label="${T('language')}">
    ${Object.entries(languages).map(([code,name]) => `<button lang="${code}" data-language="${code}"
      aria-pressed="${lang()===code}">${name}</button>`).join('')}</div>`
  $('#top').className = page ? '' : 'signed-out'
  $('#top').innerHTML = page ? `<div class="shell bar">
    <a class="wordmark" href="#overview">${mark}<span class="chip">${T('staff')}</span></a>
    <nav aria-label="${T('nav')}">${['overview','questions','live','archive'].map(k =>
      `<a href="#${k}" ${k===current?'aria-current="page"':''}>${T(k)}</a>`).join('')}</nav>
    ${toggle}<a href="/" class="text-link learner" data-leave>${T('learner')}${icon('arrowUp',16)}</a>
    <button class="text-link leave" data-leave>${T('signOut')}</button></div>`
    : `<div class="shell bar">${toggle}</div>`
}

function fieldError(input,message) {
  if (input.hasAttribute('aria-invalid')) return input.focus()
  const error = document.createElement('div')
  error.id = 'error-'+(input.closest('article')?.dataset.session || '')+'-'+input.name
  error.innerHTML = problem(message)
  input.after(error)
  const previous = input.getAttribute('aria-describedby')
  input.setAttribute('aria-invalid','true')
  input.setAttribute('aria-describedby',error.id)
  input.addEventListener('input', () => {
    input.removeAttribute('aria-invalid')
    if (previous) input.setAttribute('aria-describedby',previous)
    else input.removeAttribute('aria-describedby')
    error.remove()
  },{once:true})
  input.focus()
}

// Keep the form intact, including a selected file, if a request fails.
async function submit(form, pending, save, errorText) {
  const button = $('button[type=submit]',form)
  if (button.disabled) return
  const original = button.textContent
  button.disabled = true
  button.setAttribute('aria-busy','true')
  button.textContent = T(pending)
  $('.errors',form).replaceChildren()
  try {
    await save(Object.fromEntries(new FormData(form)))
  } catch (error) {
    if (!form.isConnected) return
    const message = errorText?.(error) ?? (error.known ? error.message : T(error.status ? 'saveError' : 'offline'))
    if (message) $('.errors',form).innerHTML = problem(esc(message))
  } finally {
    button.disabled = false
    button.removeAttribute('aria-busy')
    button.textContent = original
  }
}

function signIn(expired=false) {
  generation++
  roster = null
  reports.clear()
  header()
  document.title = T('staff')+' • Orbit'
  main.removeAttribute('aria-busy')
  main.innerHTML = `<form id="signin" class="stack">
    ${mark}<h1>${T('staff')}</h1><p class="muted" id="guide">${T('guide')}</p>
    <label>${T('code')}<input name="code" aria-describedby="guide" inputmode="numeric"
      autocomplete="one-time-code" required pattern="[0-9]{6}" minlength="6" maxlength="6"></label>
    <div class="errors">${expired ? problem(T('expired')) : ''}</div>
    <button class="button primary" type="submit">${T('open')}</button>
    <a class="text-link" href="/">${T('learner')}${arrow}</a></form>`
  const form = $('#signin')
  form.onsubmit = event => {
    event.preventDefault()
    submit(form,'checking',async ({code}) => {
      await teacher('enter',{code})
      await load()
    }, error => {
      if (error.code==='locked') return error.message
      if (error.status!==403) return T('offline')
      const input = form.elements.code
      if (!input.hasAttribute('aria-invalid')) fieldError(input,T('wrong'))
      input.select()
      return ''
    })
  }
}

// Only a tab that still shows staff content, or has not drawn anything yet, needs closing.
function closeStaffView(expired=false) {
  if (roster || !$('#signin')) signIn(expired && Boolean(roster))
}

// Signing out in one tab closes the staff view in every tab of this browser.
const leftKey = 'orbit.staff.left'
const tabs = 'BroadcastChannel' in window ? new BroadcastChannel('orbit.staff') : null
if (tabs) tabs.onmessage = event=>{ if (event.data==='left') closeStaffView() }
window.addEventListener('storage',event=>{ if (event.key===leftKey && event.newValue) closeStaffView() })

// Leaving ends the staff session, so the learner pages in this browser cannot reach the answer keys.
// The page changes only after the server has ended the session.
let leaving = false
async function leave(control) {
  if (leaving) return
  leaving = true
  const to = control.getAttribute('href') || control.dataset.to
  control.setAttribute('aria-busy','true')
  try {
    await api('teacher/leave',{})
  } catch {
    $('#leave-error')?.remove()
    main.insertAdjacentHTML('afterbegin',`<div id="leave-error" class="panel">${problem(T('leaveError'))}
      <button class="button soft" data-leave ${to?`data-to="${esc(to)}"`:''}>${T('retry')}</button></div>`)
    $('#leave-error button').focus()
    return
  } finally {
    leaving = false
    control.removeAttribute('aria-busy')
  }
  tabs?.postMessage('left')
  try { localStorage.setItem(leftKey,String(Date.now())) } catch {}
  if (to) location.href = to
  else signIn()
}

function nextStep(s, next=s.next) {
  if (!next) return T('finished')
  const topic = s.revisit.find(r=>r.lesson===next.lesson)
  const l = s.courses?.flatMap(c=>c.lessons).find(l=>l.id===next.lesson)
  let reason = esc(next.reason)
  if (lang()==='hi') {
    if (next.why==='missed' && topic) reason = T('missedReason',{topic:topicTitle(topic)})
    else if (next.why==='resume') reason = l ? T('resumeReason',{at:time(l.seconds),end:time(l.duration)}) : T('resumeShort')
    else reason = T('pathReason')
  }
  return `<b>${lessonTitle({id:next.lesson,title:next.title})}</b><small>${reason}</small>`
}

const compareTitle = students => T('compare',{first:esc(students[0].name),second:esc(students[1].name)})
function studentRow(s) {
  return `<tr data-student="${s.id}">
    <th scope="row"><a class="student-link" href="#student/${s.id}">${avatar(s)}
      <span>${nameOf(s)}<small>${language(s.lang)}</small></span></a>${s.simulated?chip('simulatedStudent'):''}</th>
    <td class="num">${small('lessons')}${count(s.lessons.watched,s.lessons.total)}</td>
    <td class="num helped">${small('helped')}${score(s.helped)}</td>
    <td class="num">${small('own')}${score(s.own)}</td>
    <td class="num">${small('revisit')}${s.revisit.length}</td>
    <td class="next">${small('step')}${nextStep(s)}</td>
    <td class="last">${small('last')}${when(s.lastActive)}</td>
  </tr>`
}
function topicRow(r) {
  const l = lessons.get(r.lesson), wrong = r.commonWrong
  return `<tr><th scope="row">${topicTitle(r)}${r.missed ? '<small class="missed-question" lang="en"></small>':''}</th>
    <td class="moment"><a class="text-link" href="${reviewPath(r)}">${lessonTitle(l)} · ${range(l.chapters[r.topic])}</a></td>
    <td class="num">${small('tried')}${r.attempted}</td><td class="num">${small('passed')}${r.passed}</td>
    <td class="num ${r.missed?'attention':''}">${small('missed')}${r.missed}</td>
    <td class="wrong">${small('wrongChoice')}${wrong ? `${letter(wrong.choice)} “${esc(wrong.text)}” · ${wrong.count}` : dash}</td></tr>`
}
function headings(keys, numeric=[]) {
  return `<thead><tr>${keys.map(k=>`<th scope="col" class="${numeric.includes(k)?'num':''}">${T(k)}</th>`).join('')}</tr></thead>`
}

// The staff API reports review status one lesson at a time. Limit concurrent reads on local SQLite.
async function reviewTotals(version) {
  const totals = {draft:0,approved:0,rejected:0}
  const topicRows = $$('.topics tbody tr')
  const ids = [...lessons.keys()]
  let firstDraft
  for (let i=0; i<ids.length; i+=3) {
    const batch = await Promise.all(ids.slice(i,i+3).map(id=>teacher('questions?lesson='+encodeURIComponent(id))))
    if (version!==generation) return
    for (const {lesson,chapters} of batch) {
      for (const ch of chapters) for (const item of ch.items) {
        totals[item.status]++
        if (item.question && item.stats.answered>item.stats.correct) {
          const index = roster.topics.findIndex(r=>r.lesson===lesson.id && r.topic===ch.index && r.missed)
          if (index>=0) {
            const cell = topicRows[index]
            $('.missed-question',cell).textContent = item.question
            $('a',cell).href = reviewPath(roster.topics[index],item.kind)
          }
        }
        if (!firstDraft && item.status==='draft') firstDraft = lessonPath(lesson.id)+'/'+encodeURIComponent(item.key)+'/draft'
      }
    }
  }
  $('#totals').innerHTML = `<b>${N('drafts',totals.draft)}</b><small>${T('approvedCount',{n:totals.approved})}
    ${totals.rejected?' · '+T('rejectedCount',{n:totals.rejected}):''}</small>`
  $('#totals').removeAttribute('aria-busy')
  if (firstDraft) {
    $('#review-link').href = firstDraft
    $('#finding').append(' · '+N('drafts',totals.draft))
  }
}

function overview() {
  const {students,topics,sessions} = roster
  const flags = students.filter(s=>s.revisit.length).map(s=>N('needs',s.revisit.length,{name:esc(s.name)}))
  const next = sessions.find(s=>new Date(s.start)>=new Date())
  const numeric = ['lessons','helped','own','revisit']
  topics.sort((a,b)=>b.missed-a.missed || b.attempted-a.attempted)
  main.innerHTML = `<div class="title"><h1>${T('overview')}</h1>
    <p id="finding">${N('studentCount',students.length)} · ${flags.join(' · ')||T('allClear')}</p></div>
    <div class="overview grid">
      <section class="panel students"><h2>${T('students')}</h2>
        <table class="list" aria-label="${T('students')}">${headings(['student',...numeric,'step','last'],numeric)}
          <tbody>${students.map(studentRow).join('')}</tbody></table>
        ${students.length===2?`<a class="button soft" href="#compare">${compareTitle(students)}</a>`:''}
      </section>
      <aside class="stack">
        <section class="panel"><h3>${T('nextClass')}</h3>
          ${next ? `<p>${sessionDate(next)}</p><b>${esc(next.title)}</b>${providerLine(next)}` : `<p class="muted">${T('noLive')}</p>`}
          <div class="actions">${next?invite(next):''}<a class="text-link" href="#live${next?'/'+next.id:'/schedule'}">${T(next?'details':'schedule')}${arrow}</a></div>
        </section>
        <section class="panel"><h3>${T('questions')}</h3>
          <div id="totals" aria-busy="true">${skeleton}</div>
          <a id="review-link" class="text-link" href="#questions">${T('reviewLink')}${arrow}</a>
        </section>
      </aside>
    </div>
    <section class="panel topics"><h2>${T('topics')}</h2>
    ${topics.length ? `<table class="list" aria-label="${T('topics')}">
      ${headings(['topic','lessonMoment','tried','passed','missed','wrongChoice'],['tried','passed','missed'])}
      <tbody>${topics.map(topicRow).join('')}</tbody></table>` : T('noTopics')}</section>`
  const version = generation
  reviewTotals(version).catch(()=>{
    if (version!==generation) return
    $('#totals').innerHTML = retry()
    $('#totals').removeAttribute('aria-busy')
  })
}

function pair(s) {
  return `<div class="pair panel">${['helped','own'].map(k=>{
    const {passed:n,total} = s[k]
    return `<div><b>${T(k)}</b><p class="figure">${total?T('passCount',{n,total}):count(n,total)}</p>
      <small>${T(k==='helped'?'helpNote':total?'ownNote':'noneOwn')}</small></div>`
  }).join('')}</div>`
}

function checkRow(a) {
  const {chapters} = lessons.get(a.lesson)
  const kind = a.kind==='review' ? 'review' : a.variant===1 ? 'recheck' : 'quiz'
  const link = `<b>${topicTitle(a)}</b><small>${lessonTitle({id:a.lesson,title:a.lessonTitle})} · ${range(chapters[a.topic])}</small>${strip(chapters,a.topic)}`
  return `<tr><td>${when(a.when)}</td><th scope="row" class="moment">
    ${a.kind==='entry'?link:`<a href="${reviewPath(a,kind)}">${link}</a>`}</th>
    <td>${T(a.kind)}</td><td class="chosen">${small('answer')}${a.choice==null?dash:letter(a.choice)+' · '+esc(a.choiceText)}</td>
    <td class="result">${chip(a.correct?'passed':'revisit')}${a.hint?`<small>${T('hint')}</small>`:''}</td>
    <td class="correct-text">${small('correct')}${esc(a.correctText)}</td></tr>`
}

function watching(c) {
  return `<tbody><tr><th class="course-name" colspan="3" scope="rowgroup">${courseTitle(c)}</th></tr>
    ${c.lessons.map(l=>`<tr><th scope="row">${lessonTitle(l)}</th>
      <td class="num"><span class="time">${count(time(l.seconds),time(l.duration))}</span>
        <span class="track" aria-hidden="true"><i style="width:${100*l.seconds/l.duration}%"></i></span></td>
      <td>${chip(l.status)}</td></tr>`).join('')}</tbody>`
}

function detail(s) {
  // Two students are compared side by side. A larger class is read from the overview.
  const other = roster.students.length===2 && roster.students.find(p=>p.id!==s.id)
  const attempts = s.attempts.filter(inCatalogue)
  main.innerHTML = `${back()}<div class="title between"><div>
    <h1>${avatar(s)}${nameOf(s)}</h1><p>${language(s.lang)} · ${N('courseCount',s.courses.length)} · ${T('last')} ${when(s.lastActive)}</p>
    ${s.simulated?chip('simulatedStudent'):''}</div>
    ${other?`<a class="button soft" href="#compare">${T('compareWith',{name:esc(other.name)})}</a>`:''}</div>
    ${pair(s)}<div class="detail grid">
    <section class="panel steps"><h2>${T('steps')}</h2>
      ${s.courses.map(c=>`<div class="step"><small>${courseTitle(c)}</small>${nextStep(s,c.next)}</div>`).join('')||T('noCourses')}</section>
    <section class="panel watching"><h2>${T('watching')}</h2>
      ${s.courses.length?`<table aria-label="${T('watching')}">${headings(['lesson','watched','status'],['watched'])}
        ${s.courses.map(watching).join('')}</table>`:T('noCourses')}</section>
    <section class="panel checks"><h2>${T('checks')}</h2>
      ${attempts.length?`<table class="list" aria-label="${T('checks')}">${headings(['when','topic','kind','answer','result','correct'])}
        <tbody>${attempts.reverse().map(checkRow).join('')}</tbody></table>`:T('noAnswers',{name:esc(s.name)})}</section>
    ${estimated(s)}</div>`
}

// A model's estimate, never a result: the note under the heading says what it is and is not.
function estimated(s) {
  const rows = (s.estimate?.topics||[]).filter(inCatalogue)
  if (s.estimate && !rows.length) return ''
  return `<section class="panel estimate"><h2>${T('estimate')}</h2>
    <p class="small-note">${s.estimate?T('estimateNote',{name:esc(s.name)})+' '+N('estimateFrom',s.estimate.answers)
      :T('estimateOff',{name:esc(s.name)})}</p>
    ${rows.length?`<table class="list" aria-label="${T('estimate')}">${headings(['topic','lesson','estimateChance'])}
      <tbody>${rows.map(r=>`<tr><th scope="row">${topicTitle(r)}</th><td>${lessonTitle(lessons.get(r.lesson))}</td>
        <td class="chance">${small('estimateChance')}${T('inTen',{n:r.inTen})}</td></tr>`).join('')}</tbody></table>`:''}</section>`
}

function compare(students) {
  if (students.length<2) {
    main.innerHTML = back()+'<h1>'+T('oneStudent')+'</h1>'
    return
  }
  const [a,b] = students
  const facts = []
  if (a.helped.passed===b.helped.passed && a.helped.total && b.helped.total) facts.push(N('same',a.helped.passed))
  for (const s of students) if (s.revisit.length) facts.push(T('missedTopic',{name:esc(s.name),title:topicTitle(s.revisit[0])}))
  const row = (title,cell) => {
    const values = students.map(cell)
    const differs = values[0]!==values[1]
    return `<tr class="${differs?'differs':''}"><th scope="row">${title}
      ${differs?`<span class="sr">${T('differs')}</span>`:''}</th>${values.map(v=>`<td>${v}</td>`).join('')}</tr>`
  }
  main.innerHTML = `${back()}<div class="title"><h1>${compareTitle(students)}</h1><p>${facts.join(' ')}</p></div>
    <div class="panel comparison"><table>
    <thead><tr><td></td>${students.map(s=>`<th class="${s.id}" scope="col"><a class="student-link" href="#student/${s.id}">
      ${avatar(s)}${nameOf(s)}<span> · ${language(s.lang)}</span></a></th>`).join('')}</tr></thead>
    <tbody>${row(T('lessons'),s=>count(s.lessons.watched,s.lessons.total))}
    ${['helped','own'].map(k=>row(T(k),s=>s[k].total?T('passCount',{n:s[k].passed,total:s[k].total}):score(s[k]))).join('')}
    ${row(T('revisit'),s=>s.revisit.map(topicTitle).join(', ')||T('allClear'))}
    ${row(T('step'),s=>nextStep(s))}
    <tr><th colspan="3" class="topic-divider">${T('byTopic')}</th></tr>
    ${roster.topics.map(r=>row(`${topicTitle(r)}<small>${lessonTitle(lessons.get(r.lesson))}</small>`,s=>{
      const last = s.attempts.findLast(a=>a.lesson===r.lesson && a.topic===r.topic)
      if (!last) return chip('notTried')
      return chip(last.correct?'passed':'revisit')+(last.choice!=null?`<small>${T('chose',{letter:letter(last.choice)})}</small>`:'')
    })).join('')}</tbody></table></div>`
}

function lessonOptions(selected) {
  return courses.map(c=>`<optgroup label="${courseTitle(c)}">${c.lessons.map(l=>
    `<option value="${esc(l.id)}" ${l.id===selected?'selected':''}>${lessonTitle(l)}</option>`).join('')}</optgroup>`).join('')
}

function sourcePanel(l, chapters, ch) {
  const head = `<div class="between"><h3>${T('source')}</h3>${motion(ch)}</div>`
  // A YouTube lecture plays from its creator's channel. Orbit holds no clip or transcript of it,
  // only its own notes on each section, so the panel links to the section's start instead.
  if (l.source) return `<aside class="panel stack source">${head}
    <p class="lecture-by">${t('youtube.lectureBy',{channel:`<b lang="en">${esc(l.source.channel)}</b>`})}
      ${l.source.title?`<small lang="en">${esc(l.source.title)}</small>`:''}</p>
    ${strip(chapters,ch.index)}
    <h4 id="notes-title">${T('notes')}</h4><p class="muted">${T('notesHelp')}</p>
    <div class="transcript read" role="region" aria-labelledby="notes-title" tabindex="0" lang="en"></div>
    <div class="playback"><a class="button soft" target="_blank" rel="noopener" href="${esc(watchUrl(l.source.video,ch.start))}">
      ${t('youtube.watchAt',{time:time(ch.start)})}${icon('arrowUp',16)}</a></div>
  </aside>`
  const movie = l.media || '/media/'+encodeURIComponent(l.id)+'.mp4'
  const captions = l.captions?.en || '/media/'+encodeURIComponent(l.id)+'.vtt'
  return `<aside class="panel stack source">${head}
    <video playsinline preload="auto" aria-label="${T('source')}" src="${esc(movie)}#t=${ch.start},${ch.end}">
      <track kind="captions" srclang="en" label="English" src="${esc(captions)}" default>
    </video>${strip(chapters,ch.index)}
    <div class="transcript read" tabindex="0" lang="en"></div>
    ${l.credit?`<details class="credit"><summary>${T('credits')}</summary><small lang="en">${esc(l.credit)}</small></details>`:''}
    <div class="playback"><div class="errors"></div><button class="button soft" data-replay>
      ${icon('replay',16)}${T('replay')} · ${motion(ch)}</button></div>
  </aside>`
}

function transcript(box, text, quote) {
  const index = quote ? text.indexOf(quote) : -1
  if (index<0) {
    box.innerHTML = esc(text)+(quote?`<blockquote class="quote">${esc(quote)}</blockquote>
      <span lang="${lang()}">${chip('missingQuote')}</span>`:'')
    return
  }
  box.innerHTML = esc(text.slice(0,index))+`<mark class="quote">${esc(quote)}</mark>`+esc(text.slice(index+quote.length))
  const mark = $('mark',box)
  box.scrollTop = mark.getBoundingClientRect().top-box.getBoundingClientRect().top-box.clientHeight/3
}

function bindPlayer(ch, item, lesson) {
  const box = $('.transcript')
  if (lesson.source) return transcript(box,ch.text,item.quote)
  const video = $('.source video'), button = $('[data-replay]')
  const replay = button.innerHTML
  const failed = () => { $('.errors',button.parentNode).innerHTML = problem(T('videoError')) }
  const track = $('track',video)
  // A long lecture's chapter text is a summary. Its verbatim evidence lives in the VTT cues.
  function showTranscript() {
    const cues = Array.from(track.track.cues || [])
      .filter(c=>c.startTime<ch.end && c.endTime>ch.start)
      .map(c=>c.getCueAsHTML().textContent.trim().replace(/\s+/g,' '))
    transcript(box,cues.join(' ') || ch.text,item.quote)
  }
  if (lesson.media) {
    box.textContent = ch.text
    track.onload = showTranscript
    track.onerror = ()=>transcript(box,ch.text,item.quote)
    if (track.readyState===2) showTranscript()
  } else transcript(box,ch.text,item.quote)
  let frame
  function stopAtEnd() {
    if (!video.isConnected) return video.pause()
    if (video.currentTime>=ch.end) video.pause()
    if (!video.paused) frame = requestAnimationFrame(stopAtEnd)
  }
  video.onerror = failed
  video.onplay = () => {
    button.innerHTML = icon('pause',16)+T('pause')
    frame = requestAnimationFrame(stopAtEnd)
  }
  video.onpause = () => {
    cancelAnimationFrame(frame)
    button.innerHTML = replay
  }
  button.onclick = async () => {
    if (!video.paused) return video.pause()
    $('.errors',button.parentNode).replaceChildren()
    video.currentTime = ch.start
    try { await video.play() } catch { failed() }
  }
}

function questionBody(item) {
  if (item.steps) return `<ol class="beats read" lang="en">${item.steps.map(step=>`<li>${esc(step)}</li>`).join('')}</ol>`
  const {answered,correct,byChoice,earlierWording} = item.stats
  return `<h3 class="question" lang="en">${esc(item.question)}</h3>
    <div class="options">${item.choices.map((choice,i)=>{
      const right = i===item.answer
      const feedback = item.edited ? null : item.feedback?.[i]
      return `<div class="option ${right?'correct':''}"><span class="letter">${letter(i)}</span>
        <div><span class="read" lang="en">${esc(choice)}</span>${right?chip('correct'):''}
        ${feedback?`<small lang="en">${esc(feedback)}</small>`:''}</div></div>`
    }).join('')}</div>
    <p class="read" lang="en">${esc(item.explanation)}</p>
    <div class="stats"><small>${T('stats',{n:answered,correct})}</small>
    <div class="bars">${byChoice.map((n,i)=>`<div>${letter(i)}<span><i class="${i===item.answer?'right':''}"
      style="width:${answered?100*n/answered:0}%"></i></span><b>${n}</b></div>`).join('')}</div>
    ${earlierWording?`<small class="earlier">${N('earlierWording',earlierWording)}</small>`:''}</div>`
}

const submitButton = (key,style='primary') => `<div class="errors"></div><button class="button ${style}" type="submit">${T(key)}</button>`
const cancel = () => `<button class="button soft" type="button" data-cancel>${T('cancel')}</button>`
function editFields(item) {
  return `<form class="stack" id="edit">
    <label>${T('question')}<textarea name="question" required maxlength="600" rows="3">${esc(item.question)}</textarea></label>
    ${item.choices.map((choice,i)=>`<label><span>${T('choice',{letter:letter(i)})}
      ${i===item.answer?' · '+T('fixed',{letter:letter(i)}):''}</span>
      <input name="choice${i}" value="${esc(choice)}" maxlength="600" required></label>`).join('')}
    <label>${T('explanation')}<textarea name="explanation" required maxlength="600" rows="3">${esc(item.explanation)}</textarea></label>
    <p class="notice">${icon('info',16)}${T('editNote')}</p>
    <div class="actions">${submitButton('save')}${cancel()}</div></form>`
}

function reviewActions(item) {
  return `<form class="actions" id="decide">
    <div class="errors"></div>
    ${item.status!=='approved'?`<button type="submit" class="button primary" data-review="approve">${T('approve')}</button>`:''}
    ${item.choices?`<button type="button" class="button soft" data-review="edit">${T('edit')}</button>`:''}
    ${item.status!=='rejected'?`<button type="button" class="button danger" data-review="reject">${T('reject')}</button>`:''}
  </form>`
}

function review(data, requested, filter='all') {
  const {lesson,chapters} = data
  const all = chapters.flatMap(ch=>ch.items)
  const filters = ['all','draft','approved','rejected']
  if (!filters.includes(filter)) filter='all'
  const visible = item=>filter==='all' || item.status===filter
  const items = all.filter(visible)
  const selected = items.find(i=>i.key===requested) || items[0]
  const active = selected && chapters.find(ch=>ch.items.includes(selected))
  const route = (key='',status=filter)=>lessonPath(lesson.id)+'/'+encodeURIComponent(key)+'/'+status
  const title = ch=>label('topic.'+lesson.id+'.'+ch.index,ch.title)+' · '+range(ch)
  const groups = chapters.filter(ch=>ch.items.some(visible))
  const course = courses.find(c=>c.id===lesson.course)
  const queue = groups.map(ch=>`<section><h3>${title(ch)}</h3>
    ${ch.items.filter(visible).map(item=>`<a data-key="${esc(item.key)}" href="${route(item.key)}"
      ${selected===item?'aria-current="true"':''}>${T(item.kind)}${chip(item.status)}</a>`).join('')}</section>`).join('')
  main.innerHTML = `<div class="review-page ${requested && selected?'show-item':''}">
    <div class="between title"><div><h1>${T('questionReview')}</h1>
      <p>${lessonTitle(lesson)}${course?' · '+courseTitle(course):''} · ${N('itemCount',all.length)} · ${N('drafts',all.filter(i=>i.status==='draft').length)}</p></div>
      <label class="pick">${T('lesson')}<select id="lesson">${lessonOptions(lesson.id)}</select></label></div>
    <div class="tabs" role="group" aria-label="${T('status')}">${filters.map(k=>
      `<a href="${route('',k)}" ${filter===k?'aria-current="true"':''}>${T(k)} ${k==='all'?all.length:all.filter(i=>i.status===k).length}</a>`).join('')}</div>
    ${!selected?`<p class="panel">${T(all.length?'noItems':'choose')}</p>`:`
    <label class="item-select">${T('items')}<select id="pick-item">${groups.map(ch=>`<optgroup label="${title(ch)}">
      ${ch.items.filter(visible).map(i=>`<option value="${route(i.key)}" ${i===selected?'selected':''}>
        ${time(ch.start)} · ${T(i.kind)} · ${T(i.status)}</option>`).join('')}</optgroup>`).join('')}</select></label>
    <a class="back items-back" href="${route()}">${icon('back',16)}${T('items')}</a>
    <div class="review-grid">
      <nav class="queue" aria-label="${T('items')}">${queue}</nav>
      <section class="panel stack item" data-item="${esc(selected.key)}">
        <div class="between"><h2 tabindex="-1">${T(selected.kind)}</h2><div class="actions">
          ${selected.origin==='ai-draft'?chip('ai'):''}${selected.edited?chip('edited'):''}${chip(selected.status)}</div></div>
        ${active.items.some(i=>i.kind==='quiz' && i.status==='approved')?'':`<p class="notice">${icon('info',16)}${T('noPractice')}</p>`}
        <div id="item-body" class="stack"></div>
      </section>
      ${sourcePanel(lessons.get(lesson.id),chapters,active)}
    </div>`}</div>`
  $('#lesson').onchange = e=>{ location.hash = lessonPath(e.target.value) }
  if (!selected) return
  $('#pick-item').onchange = e=>{ location.hash = e.target.value }
  const queueEl = $('.queue'), current = $('[aria-current]',queueEl)
  if (queueEl.clientHeight) queueEl.scrollTop = current.offsetTop - queueEl.clientHeight/3
  bindPlayer(active,selected,lessons.get(lesson.id))

  const body = $('#item-body')
  function show(mode) {
    body.innerHTML = mode==='edit' ? editFields(selected) : questionBody(selected)+(mode==='reject'?
      `<form class="stack" id="reject"><label>${T('reason')}<input name="reason" maxlength="300"></label>
        <div class="actions">${submitButton('rejectItem','danger-fill')}${cancel()}</div></form>` : reviewActions(selected))
    const form = $('form',body)
    form.onsubmit = e=>{
      e.preventDefault()
      const action = mode || 'approve'
      submit(form,'saving',async fields=>{
        const payload = {key:selected.key,action}
        if (action==='edit') {
          for (const [key,value] of Object.entries(fields)) {
            if (!value.trim()) return fieldError(form.elements[key],T('required'))
          }
          const choices = [0,1,2].map(i=>fields['choice'+i].trim())
          const lower = choices.map(s=>s.toLowerCase())
          const duplicate = lower.findIndex((s,i)=>lower.indexOf(s)!==i)
          if (duplicate>=0) return fieldError(form.elements['choice'+duplicate],T('unique'))
          const changes = {}
          for (const k of ['question','explanation']) if (fields[k].trim()!==selected[k]) changes[k]=fields[k].trim()
          if (choices.some((v,i)=>v!==selected.choices[i])) changes.choices = choices
          if (!Object.keys(changes).length) return show()
          payload.changes = changes
        }
        if (action==='reject') payload.reason = fields.reason.trim()
        await teacher('review',payload)
        if (!form.isConnected) return
        toast(T('done.'+action))
        const index = items.indexOf(selected)
        const next = [...items.slice(index+1),...items.slice(0,index)].find(i=>i.status==='draft')
        const removed = filter!=='all' && action!=='edit'
        const key = next?.key || (removed ? items[index+1]?.key || items[index-1]?.key : selected.key)
        history.replaceState(null,'',route(key))
        await load()
        $('.item h2')?.focus({preventScroll:true})
      })
    }
    if (mode) {
      $('[data-cancel]',form).onclick = ()=>{ show(); $('[data-review="'+mode+'"]')?.focus() }
      $('input,textarea',form).focus()
    } else {
      for (const button of $$('button[type=button]',form)) button.onclick = ()=>show(button.dataset.review)
    }
  }
  show()
}

const sessionDate = s=>when(s.start,true)+' · '+T('min',{n:s.minutes})
const providerLine = s=>`<div class="provider"><span lang="en">${providers[s.provider]}</span>${chip(s.simulated?'simulated':'real')}</div>`
// A real link was checked by the server: https, on the provider's own host.
const joinLink = s=>s.simulated?`<span class="url" title="${esc(s.joinUrl)}">${esc(s.joinUrl)}</span>`
  :`<a class="url" lang="en" href="${esc(s.joinUrl)}" target="_blank" rel="noopener noreferrer">${esc(s.joinUrl)}</a>`
const canFetch = s=>!s.simulated && connected[s.provider]
const invite = s=>`<a class="text-link" href="/api/teacher/sessions/${s.id}/invite.ics" download>${icon('book',16)}${T('invite')}</a>`
const demoText = provider=>T(connected[provider]?'demoReal':'demo',{provider:providers[provider]})
const connections = ()=>`<ul class="connections" aria-label="${T('connections')}">${Object.entries(providers).map(([id,name])=>
  `<li><span lang="en">${name}</span>${chip(connected[id]?'connected':'notConnected')}</li>`).join('')}</ul>`
function scheduleForm() {
  return `<form id="schedule" class="panel stack">
    <h2>${T('schedule')}</h2>
    <label>${T('title')}<input name="title" required maxlength="120"></label>
    <label>${T('course')}<select name="course" required>${courses.map(c=>
      `<option value="${esc(c.id)}">${courseTitle(c)}</option>`).join('')}</select></label>
    <div class="date-time">
      <label>${T('date')}<input type="date" name="date" required></label>
      <label>${T('start')}<input type="time" name="start" required></label></div>
    <label>${T('length')}<input type="number" name="minutes" min="5" max="480" value="45" required></label>
    <fieldset><legend>${T('provider')}</legend>
      <div class="seg providers">${Object.entries(providers).map(([id,name])=>
        `<label lang="en"><input type="radio" name="provider" value="${id}" ${id==='zoom'?'checked':''}>${name}</label>`).join('')}</div>
      <p id="demo" class="muted" aria-live="polite">${demoText('zoom')}</p></fieldset>
    ${submitButton('create')}</form>`
}

// A report row can name a student who has since left the class list. The row keeps the name
// the report gave and counts as not on the list.
function attendanceResult(session) {
  const {rows,unmatched} = session.attendance
  const report = reports.get(session.id)
  const n = rows.length+unmatched
  if (!n) return ''
  return `${report?`<p>${T('format',{provider:providers[report.format],n})}</p>`:''}
    ${rows.length?`<table class="list" aria-label="${T('attendance')}">
      ${headings(['reportName','student','minutes','joined','left'],['minutes'])}
      <tbody>${rows.map(r=>`<tr><th scope="row">${esc(r.name)}</th>
        <td>${small('student')}${student(r.student)?nameOf(student(r.student)):`<span class="muted">${T('unmatched')}</span>`}</td>
        <td class="num">${small('minutes')}${r.minutes}</td>
        <td>${small('joined')}${esc(r.joined)||dash}</td><td>${small('left')}${esc(r.left)||dash}</td>
        </tr>`).join('')}</tbody></table>`:`<p class="notice">${T('noMatch')}</p>`}
    ${unmatched?`<p>${T('unmatched')} · ${report?report.unmatched.map(esc).join(', '):unmatched}</p>`:''}`
}

function matched({rows,unmatched}) {
  const total = rows.length+unmatched
  return total ? T('matched',{n:rows.filter(r=>student(r.student)).length,total}) : T('noReport')
}

function sessionRow(s) {
  const provider = reports.get(s.id)?.format || s.provider
  const recording = lessons.get(s.recordingLesson)
  return `<article data-session="${s.id}">
    <p class="muted">${sessionDate(s)}</p><h3 tabindex="-1">${esc(s.title)}</h3>
    <p class="muted">${label('course.'+s.course,s.courseTitle)}</p>
    <div class="join">${providerLine(s)}${joinLink(s)}</div>
    <div class="actions">${invite(s)}<button class="text-link remove" data-remove>${T('remove')}</button></div>
    <details class="attendance"><summary>${T('attendance')}<small>${matched(s.attendance)}</small></summary>
      ${canFetch(s)?`<form class="stack fetch"><small>${T('fetchNote',{provider:providers[s.provider]})}</small>
        <div class="errors"></div><button class="button soft" type="submit">${T('fetch',{provider:providers[s.provider]})}</button></form>`:''}
      <form class="stack import">
        <label>${T('provider')}<select name="provider">${Object.entries(providers).map(([id,name])=>
          `<option lang="en" value="${id}" ${id===provider?'selected':''}>${name}</option>`).join('')}</select></label>
        <label>${T('file')}<input type="file" name="file" accept=".csv,.tsv,.txt,text/csv"></label>
        <label>${T('paste')}<textarea name="csv" rows="2"></textarea></label>
        <small>${T('replace')}</small>${submitButton('import','soft')}
      </form>
      <div class="report" aria-live="polite">${attendanceResult(s)}</div>
    </details>
    <details class="recording"><summary>${T('recording')}<small>${recording?lessonTitle(recording):T('none')}</small></summary>
      <form class="stack"><label>${T('lesson')}<select name="lesson" required>
        <option value="">${T('chooseLesson')}</option>${lessonOptions(s.recordingLesson)}</select></label>
        ${submitButton('attach','soft')}</form>
      <div class="attached" aria-live="polite">${recording?T('attached'):''}</div>
    </details></article>`
}

// Teams can export tab-separated UTF-16, sometimes without a byte order mark.
async function readReport(file) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let encoding = 'utf-8'
  if (bytes[0]===255 && bytes[1]===254) encoding = 'utf-16le'
  else if (bytes[0]===254 && bytes[1]===255) encoding = 'utf-16be'
  else {
    const sample = bytes.subarray(0,256)
    const zeros = [0,0]
    sample.forEach((value,i)=>{ if (value===0) zeros[i%2]++ })
    if (Math.max(...zeros)>sample.length/5) encoding = zeros[0]>zeros[1]?'utf-16be':'utf-16le'
  }
  return new TextDecoder(encoding,{fatal:true}).decode(bytes)
}

function bindSession(article,s) {
  const attendance = $('.attendance form.import',article)
  const {file,csv,provider} = attendance.elements
  const listed = result=>{
    reports.set(s.id,{format:result.format,unmatched:result.unmatched})
    s.attendance.rows = result.matched
    s.attendance.unmatched = result.unmatched.length
    $('.attendance small',article).textContent = matched(s.attendance)
    const report = $('.report',article)
    report.innerHTML = attendanceResult(s)
    report.scrollIntoView({block:'nearest'})
  }
  const fetched = $('.attendance form.fetch',article)
  if (fetched) fetched.onsubmit = e=>{
    e.preventDefault()
    submit(fetched,'fetching',async ()=>{
      const result = await teacher('sessions/'+s.id+'/attendance/fetch',{})
      if (article.isConnected) listed(result)
    })
  }
  file.onchange = ()=>{ if (file.files.length) { csv.value=''; csv.dispatchEvent(new Event('input')) } }
  csv.oninput = ()=>{ if (csv.value.trim()) { file.value=''; file.dispatchEvent(new Event('input')) } }
  attendance.onsubmit = e=>{
    e.preventDefault()
    submit(attendance,'importing',async fields=>{
      if (!fields.file.name && !fields.csv.trim()) return fieldError(csv,T('needReport'))
      if (fields.file.size>524288) return fieldError(file,T('tooLarge'))
      const text = fields.file.name ? await readReport(fields.file) : fields.csv
      const result = await teacher('sessions/'+s.id+'/attendance',{provider:fields.provider,csv:text})
      if (article.isConnected) listed(result)
    },error=>error.status===413?T('tooLarge'):!error.status?T('offline'):
      error.known&&error.code!=='attendance_format'?error.message:T('badReport',{provider:providers[provider.value]}))
  }
  // Deleting asks once more in place, then redraws the list the server sends back.
  const remove = $('[data-remove]',article)
  remove.onclick = async ()=>{
    if (!remove.dataset.sure) {
      remove.dataset.sure = '1'
      remove.classList.add('danger-text')
      remove.textContent = T('removeSure')
      remove.onblur = ()=>{ delete remove.dataset.sure; remove.classList.remove('danger-text'); remove.textContent = T('remove') }
      return
    }
    remove.onblur = null
    remove.disabled = true
    try {
      const {sessions,meeting} = await teacher('sessions/'+s.id,undefined,{method:'DELETE'})
      reports.delete(s.id)
      roster.sessions = sessions
      if (!article.isConnected) return
      live()
      // The class is gone from Orbit either way. A meeting the provider still holds is named.
      toast(meeting==='kept'?T('removedKept',{provider:providers[s.provider]}):T('removed'))
      ;($('article h3') || $('#schedule [name=title]')).focus({preventScroll:true})
    } catch (error) {
      if (error.status===403) return
      remove.disabled = false
      toast(error.known ? error.message : T(error.status ? 'saveError' : 'offline'))
    }
  }
  const recording = $('.recording form',article)
  recording.onsubmit = e=>{
    e.preventDefault()
    submit(recording,'saving',async ({lesson})=>{
      const updated = await teacher('sessions/'+s.id+'/recording',{lesson})
      if (!article.isConnected) return
      s.recordingLesson = updated.recordingLesson
      $('.recording small',article).innerHTML = lessonTitle(lessons.get(s.recordingLesson))
      $('.attached',article).textContent = T('attached')
    })
  }
}

function live(target) {
  const {sessions} = roster
  main.innerHTML = `<div class="title between"><h1>${T('live')}</h1>
    <button class="text-link schedule-jump">${T('schedule')}${icon('down',16)}</button></div>
    <p class="notice">${icon('info',16)}${T(Object.values(connected).some(Boolean)?'noticeSome':'notice')}</p>
    ${connections()}
    <div class="grid live"><section class="panel scheduled"><h2>${T('scheduled')}</h2>
      <div id="sessions">${sessions.map(sessionRow).join('')||`<p class="muted">${T('empty')}</p>`}</div></section>
      ${scheduleForm()}</div>`
  const form = $('#schedule')
  const jump = ()=>{ form.scrollIntoView({block:'start'}); form.elements.title.focus({preventScroll:true}) }
  $('.schedule-jump').onclick = jump
  for (const article of $$('article')) bindSession(article,sessions.find(s=>s.id===article.dataset.session))
  form.onchange = e=>{
    $('#demo').textContent = demoText(form.elements.provider.value)
    if (e.target===form.elements.date) form.elements.start.dispatchEvent(new Event('input'))
  }
  form.onsubmit = e=>{
    e.preventDefault()
    submit(form,'scheduling',async ({title,course,date,start,minutes,provider})=>{
      if (!title.trim()) return fieldError(form.elements.title,T('required'))
      start = date+'T'+start
      if (new Date(start)<=new Date()) return fieldError(form.elements.start,T('future'))
      const session = await teacher('sessions',{title,course,start,minutes:Number(minutes),provider})
      if (!form.isConnected) return
      if (!sessions.length) $('#sessions').replaceChildren()
      sessions.unshift(session)
      $('#sessions').insertAdjacentHTML('afterbegin',sessionRow(session))
      bindSession($('article'),session)
      form.reset()
      $('#demo').textContent = demoText('zoom')
      $('article h3').focus()
    })
  }
  if (target==='schedule') jump()
  else if (target) $$('article').find(a=>a.dataset.session===target)?.querySelector('h3').focus()
}

function loading(page,id) {
  const title = page==='questions'?T('questionReview'):page==='student'?esc(student(id)?.name):
    page==='compare' && roster.students.length===2?compareTitle(roster.students):page==='live'?T('live'):
    page==='archive'?T('archive.heading'):T('overview')
  main.setAttribute('aria-busy','true')
  main.innerHTML = `<h1 class="title">${title}</h1>`+(page==='questions'?
    `<div class="review-grid">${panelBars(8)}${panelBars(5)}${panelBars(4)}</div>`:
    page==='compare'?panelBars(8):`<div class="grid overview">${panelBars(3)}${panelBars(2)}</div>${panelBars(4)}`)
}

async function load() {
  $('video')?.pause()
  const version = ++generation
  const [page,id,key,filter] = location.hash.slice(1).split('/').map(part=>{
    try { return decodeURIComponent(part) } catch { return '' }
  })
  const route = ['student','compare','questions','live','archive'].includes(page) ? page : 'overview'
  try {
    if (roster) { header(route); loading(route,id) }
    // Class creates this browser's two personas. Only then read the lesson catalogue.
    if (!roster || route!=='questions') {
      const result = await teacher('class')
      if (version!==generation) return
      roster = result
      header(route)
      loading(route,id)
    }
    if (!courses) {
      const state = await api('state')
      if (version!==generation) return
      courses = state.courses
      lessons = new Map(courses.flatMap(c=>c.lessons.map(l=>[l.id,l])))
    }
    roster.topics = roster.topics.filter(inCatalogue)
    window.scrollTo(0,0)
    if (route==='student') {
      if (!student(id)) main.innerHTML = back()+'<h1>'+T('unknown')+'</h1>'
      else {
        const record = await teacher('student/'+encodeURIComponent(id))
        if (version!==generation) return
        detail(record)
      }
    } else if (route==='compare') {
      const students = await Promise.all(roster.students.slice(0,2).map(s=>teacher('student/'+s.id)))
      if (version!==generation) return
      compare(students)
    } else if (route==='questions') {
      const lesson = lessons.has(id)?id:lessons.keys().next().value
      const result = await teacher('questions?lesson='+encodeURIComponent(lesson))
      if (version!==generation) return
      review(result,key,filter)
    } else if (route==='live') {
      connected = await teacher('meetings')
      if (version!==generation) return
      live(id)
    } else if (route==='archive') {
      await archivePage(main,{teacher,courses,courseTitle,submit,problem,sessions:()=>roster.sessions,
        live:()=>version===generation && main.isConnected})
      if (version!==generation) return
    }
    else overview()
    main.removeAttribute('aria-busy')
    document.title = $('h1').textContent.trim()+' • Orbit'
    if (!main.contains(document.activeElement)) main.focus({preventScroll:true})
  } catch (err) {
    if (version!==generation) return
    if (err.status===403) return signIn(Boolean(roster))
    main.removeAttribute('aria-busy')
    main.innerHTML = `<h1>${T('staff')}</h1><div class="panel">${retry()}</div>`
    if (!(err instanceof TypeError && err.message==='Failed to fetch') && !err.status) console.error(err)
  }
}

$('.skip').onclick = e=>{ e.preventDefault(); main.focus() }
document.addEventListener('click',async event=>{
  const row = event.target.closest('[data-student]')
  if (row && !event.target.closest('a') && !getSelection().toString()) $('.student-link',row).click()
  if (event.target.closest('[data-retry]')) load()
  const exit = event.target.closest('[data-leave]')
  if (exit) {
    event.preventDefault()
    return leave(exit)
  }
  const button = event.target.closest('[data-language]')
  if (!button || button.dataset.language===lang()) return
  setLang(button.dataset.language)
  localStorage.setItem(storeKey,lang())
  if (roster) await load()
  else signIn()
  $('[data-language="'+lang()+'"]').focus({preventScroll:true})
})
window.addEventListener('hashchange',load)
load()
