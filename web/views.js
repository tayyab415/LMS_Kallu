import { capital, chip, courseArt, duration, escape as e, findLesson, icon,
  lessonStatus, modal, modalTitle, owner, segments, span, strip, targetLesson, time } from './shared.js'
import { answers, dueNow } from './review.js'
import { locale, t, tn } from './i18n.js'

const startLink = (l, label, cls='primary') =>
  `<a class="button ${cls}" data-play href="#watch/${l.id}${l.reviewTopic==null?'':'/'+l.reviewTopic}">${icon('play',16)}${label}</a>`
const mainLink = (to, label) => `<a class="text-link" href="#${to}">${label} ${icon('arrow',16)}</a>`
const head = (title, extra='') => `<div class="section-title"><h2>${title}</h2>${extra}</div>`
// A subject the table doesn't know (a new course) shows its own name.
const topicName = id => { const key='topic.'+id, name=t(key); return name===key ? capital(id) : name }
const nOf = (n, total) => t('common.nOf',{n,total})
const size = c => `${tn('common.lessons',c.lessons.length)} · ${duration(c.duration)}`
// The two sample learners. Their language is written in its own script.
const tongues = {en:['en','English'], hi:['hi','हिन्दी']}
// Recorded lectures sit on their own shelf, apart from the short courses and from suggestions.
const shelf = (courses, pitch) => courses.length ? `<section class="collection lectures">${head(t('library.lectures'))}
  <p class="shelf-note">${t('library.lecturesLead')}</p><div class="grid">${courses.map(c=>card(c,pitch)).join('')}</div></section>` : ''
const lectures = state => state.courses.filter(c=>c.kind==='lecture')
const providers = {zoom:'Zoom', meet:'Google Meet', teams:'Microsoft Teams'}
// Saved ids can outlive the catalogue: a hidden course or a class recording may name something
// that is no longer offered. Those are left out wherever ids become courses or lessons.
const coursesFor = (state, ids) => ids.map(id=>state.courses.find(c=>c.id===id)).filter(Boolean)
const outside = (href, label) => `<a class="text-link" target="_blank" rel="noopener" href="${e(href)}">${label} ${icon('arrowUp',14)}</a>`

export function navbar(state, page) {
  const current = page === 'course' || page === 'watch' ? 'courses' : page
  const name = e(state.name || t('nav.learner'))
  return `<div class="shell nav-inner">
    <a class="wordmark" href="#today" aria-label="${t('nav.home')}"><img src="/assets/art/mark.svg" alt="" width="28" height="28"><span lang="en">Orbit</span></a>
    <nav aria-label="${t('nav.main')}">${[['today','nav.dashboard'],['courses','nav.courses'],['archive','archive.title'],['explore','nav.explore']]
      .map(([route,label])=>`<a href="#${route}" ${current===route?'aria-current="page"':''}>${t(label)}</a>`).join('')}</nav>
    <div class="actions">
      <button class="search" data-search aria-label="${t('search.title')}" aria-keyshortcuts="Meta+k Control+k">${icon('search',18)}<span>${t('nav.search')}</span><kbd lang="en">${/Mac|iPad|iPhone/.test(navigator.platform)?'⌘':'Ctrl '}K</kbd></button>
      <div class="lang seg" role="group" aria-label="Language / भाषा">${Object.values(tongues).map(([code,label])=>
        `<button data-lang="${code}" lang="${code}" aria-pressed="${state.lang===code}">${label}</button>`).join('')}</div>
      <a class="avatar ${state.persona||'own'}" href="#profile" aria-label="${t('nav.profileOf',{name})}" ${page==='profile'?'aria-current="page"':''}>${e(Array.from(state.name || t('nav.learner'))[0].toUpperCase())}</a>
      <div class="persona-wrap">
        <button class="persona" data-personas aria-haspopup="menu" aria-expanded="false" aria-controls="persona-menu"
          aria-label="${t('nav.switchLearner',{name})}"><span>${name}</span>${icon('down',16)}</button>
        <div class="menu" id="persona-menu" role="menu" aria-label="${t('nav.sampleLearners')}" hidden>
          ${state.personas.map(p=>{
            const on=p.id===state.persona
            const [code,label]=tongues[on?state.lang:p.lang] || tongues.en
            return `<button role="menuitemradio" aria-checked="${on}" data-persona="${p.id}"><i class="dot ${p.id}"></i>
              <span>${e(p.name)}</span><small lang="${code}">${label}</small>${on?icon('check',16):''}</button>`
          }).join('')}
          <button role="menuitem" class="staff-link" data-restore-samples>${icon('replay',16)}${t('samples.restore')}</button>
          <a role="menuitem" href="/teacher">${t('nav.teacher')} ${icon('arrowUp',14)}</a>
        </div>
      </div>
    </div></div>`
}

function metrics(state) {
  const courses = state.courses.filter(c=>c.enrolled)
  const all = courses.flatMap(c=>c.lessons)
  const seconds = all.reduce((n,l)=>n+l.seconds,0)
  const total = all.reduce((n,l)=>n+l.duration,0)
  const checks = all.flatMap(l=>l.checks.map(r=>({...r,lesson:l})))
  // "With help" is open-book practice beside the lesson, and a next-day review answered after its hint.
  // Entry checks and reviews from memory are unaided. The server marks each check, so the lists
  // match the two figures, which are its count and the same one the teacher sees.
  return {courses, checks, all, tally:state.summary, pct: total ? Math.floor(seconds*100/total) : 0,
    helped:checks.filter(r=>r.helped), own:checks.filter(r=>!r.helped),
    missed:checks.filter(r=>!r.correct), watched:all.filter(l=>l.watched).length}
}
function summary(m) {
  const rows = [
    [t('summary.lessons'),nOf(m.watched,m.all.length)],
    [t('results.helped'),nOf(m.tally.helped.passed,m.tally.helped.total)],
    [t('results.own'),nOf(m.tally.own.passed,m.tally.own.total)],
    [t('summary.revisit'),m.missed.length],
  ]
  return `<a class="summary panel" href="#profile"><div class="row-between"><h2>${t('summary.results')}</h2>${icon('arrowUp',18)}</div>
    <dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl></a>`
}

export function interestChoices(state) {
  return `<div class="chips">${state.topics.map(id=>
    `<label><input type="checkbox" name="topics" value="${e(id)}" ${state.interests.includes(id)?'checked':''}><span>${icon('check',14)}${e(topicName(id))}</span></label>`).join('')}</div>`
}

function feature(state, m) {
  const block = (c, copy, cls='') => `<section class="feature panel ${cls}"><div class="cover">${courseArt(c,'big-cover')}</div>
    <div class="feature-copy">${copy}</div></section>`
  let lesson = findLesson(state, state.resume)
  let course = lesson && owner(state,lesson.id)
  if (!lesson || !course.enrolled || !course.path.includes(lesson.id) || lesson.watched) {
    const c = course?.path.length ? course : m.courses.find(c=>c.path.length)
    if (c) { course=c; lesson=targetLesson(c) }
    else if (m.courses.length) {
      const c = m.courses.find(c=>c.fullPath.length) || course || m.courses[0]
      return block(c,`<p class="lesson-byline">${t(c.fullPath.length?'feature.another':'feature.caughtUp')}</p>
        <h2>${t(c.fullPath.length?'feature.nextGoal':'feature.nextCourse')}</h2>
        <div class="feature-actions"><a class="button primary" href="${c.fullPath.length?'#course/'+c.id:'#explore'}">${t(c.fullPath.length?'course.planTime':'common.exploreCourses')} ${icon('arrow',16)}</a></div>`)
    }
  }
  if (!lesson) {
    const first=state.interests.length && state.courses.find(c=>c.id===state.picks[0])
    const c=first || state.courses[0]
    const edit=`<button class="${first?'text-link':'button primary'}" data-interests>${t(first?'common.editInterests':'feature.chooseInterests')}</button>`
    const open=`<a class="${first?'button primary':'text-link'}" href="${first?'#course/'+c.id:'#explore'}">${t(first?'feature.viewCourse':'common.exploreCourses')} ${icon('arrow',16)}</a>`
    return block(c,`<p class="lesson-byline">${t(first?'feature.placeToStart':'feature.startHere')}</p>
      <h2>${first?e(c.title):t('feature.ask')}</h2>
      ${first?`<p>${e(c.reason)}</p>`:''}
      <div class="feature-actions">${first?open+edit:edit+open}</div>`,'starter')
  }
  const number = course.lessons.indexOf(lesson)+1
  const at = lesson.reviewTopic!=null ? lesson.chapters[lesson.reviewTopic].start :
    lesson.position >= span(lesson) - .2 ? 0 : lesson.position
  return block(course,`<a class="lesson-byline" href="#course/${course.id}">${e(course.title)} · ${t('common.lessonOf',{n:number,total:course.lessons.length})}</a>
    <h2>${e(lesson.title)}</h2>
    <div class="moment-row">${strip(lesson,at)}<span>${t('common.timeOf',{at:time(at),total:time(span(lesson))})}</span></div>
    <div class="feature-actions">${startLink(lesson, t(lesson.result===false ? 'feature.review' : at ? 'common.resumeLesson' : 'feature.start'))}
      <a class="text-link" href="#course/${course.id}">${t('feature.outline')}</a></div>`)
}

// Meeting links are placeholders until a provider account is connected, and say so.
// The year shows only when it is not this one.
const classTime = s => new Date(s.start).toLocaleString(locale(),{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',
  year:new Date(s.start).getFullYear()===new Date().getFullYear()?undefined:'numeric'})
const provider = s => `<span lang="en">${providers[s.provider]||e(s.provider)}</span>`
// What the trainer filed under a class in the archive: its recording first, then its documents by name.
const material = s => (s.material??[]).map(m=>`<a class="text-link" href="#archive/${e(m.id)}" ${m.kind==='recording'?'data-recording':''}
  >${icon(m.kind==='recording'?'play':'file',14)}${m.kind==='recording'?t('live.recording'):e(m.title)}</a>`).join('')
// The server sends classes still to come first, then ended ones that have a recording or material.
function liveClasses(state, alone) {
  if(!state.sessions.length)return ''
  const row=s=>{
    const c=state.courses.find(c=>c.id===s.course)
    // A recording can sit in a course this learner hasn't joined: joining comes with opening it.
    const home=s.recordingLesson && owner(state,s.recordingLesson)
    const joined=home?.enrolled
    return `<li><div><time datetime="${e(s.start)}">${e(classTime(s))} · ${t('unit.min',{n:s.minutes})}</time>
      <b>${e(s.title)}</b><small>${c?e(c.title)+' · ':''}${provider(s)}</small></div>
      <div class="live-actions">${material(s)}${home
        ?joined?`<a class="text-link" href="#watch/${e(s.recordingLesson)}" data-play>${icon('play',14)}${t('live.recording')}</a>`
          :`<button class="text-link" data-start="${e(s.recordingLesson)}">${icon('play',14)}${t('live.recording')}</button>`
        :s.ended?'':`${s.simulated?chip('warn','info',t('live.simulated')):''}
          ${s.simulated?`<button class="text-link" data-join="${e(s.id)}" aria-haspopup="dialog" aria-label="${t('live.joinLabel',{title:e(s.title)})}">${t('live.join')}</button>`
          :`<a class="text-link" href="${e(s.joinUrl)}" target="_blank" rel="noopener">${t('live.join')} ${icon('arrowUp',14)}</a>`}`}
      </div></li>`
  }
  const list=(rows,title)=>rows.length?`${title?`<h3>${title}</h3>`:''}<ul>${rows.map(row).join('')}</ul>`:''
  // A finished class is listed for its recording, so one whose lesson is gone has nothing to offer.
  const coming=state.sessions.filter(s=>!s.ended)
  const past=state.sessions.filter(s=>s.ended && (!s.recordingLesson || owner(state,s.recordingLesson)))
  if(!coming.length && !past.length)return ''
  return `<section class="live-classes panel ${alone?'alone':''}"><h2>${t('live.title')}</h2>
    ${list(coming)}${list(past,coming.length?t('live.past'):'')}</section>`
}

// No meeting account is connected, so Join explains the link instead of opening a page that does not exist.
export function joinDialog(s) {
  if(!s)return
  modal(`${modalTitle(s.title)}
    <p class="dialog-intro">${e(classTime(s))} · ${t('unit.min',{n:s.minutes})} · ${provider(s)}</p>
    <div class="hint"><b>${t('live.simulated')}</b><p>${t('live.simulatedText')}</p></div>
    <p class="small-note join-url" lang="en">${e(s.joinUrl)}</p>
    <div class="form-actions"><button class="button primary wide" data-close autofocus>${t('common.close')}</button></div>`)
}

function card(c, pitch=false) {
  const next = targetLesson(c)
  const label = next ? `${t(next.result===false ? 'status.revisit' : 'card.next')} · ${e(next.title)}` :
    t(c.fullPath.length ? 'card.planAnother' : 'card.complete')
  return `<a class="course-card panel" href="#course/${c.id}">
    <div class="card-art">${courseArt(c)}</div>
    <div class="card-info"><h3>${e(c.title)}</h3>
    ${c.source?`<span class="card-source">${e(c.source.name)} · ${e(c.source.licence)}</span>`:''}
    ${!pitch && c.enrolled?`<div class="card-progress">${segments(c)}<span>${t('player.lessonsWatched',{n:c.lessons.filter(l=>l.watched).length,total:c.lessons.length})}</span></div>
      <p class="card-next">${label}</p>`:
      `<p>${e(c.reason || c.description)}</p><span class="card-label">${c.enrolled?t('card.enrolled')+' · ':''}${size(c)}</span>`}
    </div></a>`
}

function suggestion(c) {
  return `<div class="suggestion">${card(c,true)}
    <button class="hide-pick" data-hide="${c.id}" aria-label="${t('suggest.hideLabel',{title:e(c.title)})}">${t('suggest.hide')}</button></div>`
}

export function today(state) {
  const m = metrics(state)
  const welcome = m.courses.length ? 'today.welcomeBack' : 'today.welcome'
  const greeting = state.name ? t(welcome+'Name',{name:e(state.name.split(/\s+/)[0])}) : t(welcome)
  const featured=!m.courses.length && state.interests.length && state.picks.length
  const picks = coursesFor(state,state.picks.slice(featured?1:0))
  const hidden = coursesFor(state,state.hidden).length
  if(featured)picks.push(...state.courses.filter(c=>!state.picks.includes(c.id) && !state.hidden.includes(c.id) && c.kind!=='lecture'))
  const due=state.review.due.length, live=state.sessions.length
  const short=m.courses.filter(c=>c.kind!=='lecture')
  // When the learner's visits give an order for the next step, the shelf follows it and says why.
  const ranked=(state.nextCourses || []).map(id=>short.find(c=>c.id===id)).filter(Boolean)
  const shown=(ranked.length?ranked:short).slice(0,3)
  return `<div class="welcome"><h1>${greeting}</h1>
      <time>${new Date().toLocaleDateString(locale(),{weekday:'long',day:'numeric',month:'long'})}</time></div>
    <div class="overview">${feature(state,m)}${summary(m)}${dueNow(state,false,!live)}${liveClasses(state,!due)}</div>
    ${short.length?`<section class="collection">${head(t('nav.courses'),mainLink('courses',t('today.viewAll')))}
      ${ranked.length?`<details class="course-order"><summary>${t('today.whyOrder')}</summary>
        <p>${t(['session','timing'].includes(state.nextCoursesBy)?'today.order.'+state.nextCoursesBy:'today.order.sequence')}</p>
        <a class="text-link" href="#profile">${t('today.order.manage')}</a></details>`:''}
      <div class="grid">${shown.map(c=>card(c)).join('')}</div></section>`:''}
    ${picks.length?`<section class="collection">${head(t(featured?'library.more':m.courses.length?'today.recommended':'common.exploreCourses'),mainLink('explore',t('today.browseAll')))}
      <div class="grid">${picks.map(suggestion).join('')}</div></section>`:''}
    ${hidden?`<a class="text-link manage-hidden" href="#profile">${t('today.manageHidden',{n:hidden})}</a>`:''}
    ${shelf(lectures(state))}`
}

export function library(state, explore) {
  const m = metrics(state)
  const picks = coursesFor(state,state.picks)
  const rest = state.courses.filter(c=>!state.picks.includes(c.id) && c.kind!=='lecture')
  const grid = cs => `<div class="grid">${cs.map(c=>card(c,explore)).join('')}</div>`
  if (explore) return `<div class="page-lead"><h1>${t('nav.explore')}</h1>
    <p>${t('library.exploreLead')}</p></div>
    ${picks.length?`<section class="collection">${head(t(state.interests.length||m.courses.length?'library.forYou':'library.placesToStart'),mainLink('profile',t('common.editInterests')))}<div class="grid">${picks.map(suggestion).join('')}</div></section>`:''}
    ${rest.length?`<section class="collection">${head(t(!picks.length?'library.all':rest.every(c=>c.enrolled)?'library.alreadyIn':'library.more'))}${grid(rest)}</section>`:''}
    ${shelf(lectures(state),true)}`
  return `<div class="page-lead"><h1>${t('nav.courses')}</h1><p>${t(m.courses.length?'library.coursesLead':'library.none')}</p></div>
    ${grid(m.courses.filter(c=>c.kind!=='lecture'))}${shelf(lectures(state).filter(c=>c.enrolled))}<a class="button soft after-grid" href="#explore">${icon('plus',16)}${t('common.exploreCourses')}</a>`
}

export function courseView(state,c) {
  const chosen = targetLesson(c)
  const order = c.path.map(id=>findLesson(state,id)).filter(Boolean)
  const recommendation = t(c.budget===null ? 'course.suggestedPath' : 'course.thisSession')
  const length = order.reduce((n,l)=>n+l.duration,0)
  const remaining = c.remaining === null ? '' : `<span>${t('course.remaining',{time:duration(c.remaining)})}</span>`
  const tip = t(c.fullPath.length ? 'course.noFit' : 'course.covered')
  const back = c.enrolled ? 'courses' : 'explore'
  const number = l => c.lessons.indexOf(l)+1
  return `<a class="back" href="#${back}">${icon('back',16)}${t(c.enrolled?'nav.courses':'nav.explore')}</a>
    <section class="map-intro">${courseArt(c)}
      <div class="intro-copy"><h1>${e(c.title)}</h1><p>${e(c.description)}</p>
        <div class="facts">${c.credit?`${tn('common.lessons',c.lessons.length)} · ${t('youtube.ofSections',{time:duration(c.duration)})}`:size(c)}${c.source?` · ${e(c.source.name)}, ${e(c.source.licence)}`:''}</div>
        ${c.credit?`<p class="course-credit">${t('youtube.course.credit',{channel:`<b>${e(c.credit.channel)}</b>`})}</p>
          ${outside(c.credit.playlist,t('youtube.course.series'))}`:''}</div>
      ${c.enrolled?`<div class="intro-progress"><div class="row-between"><span>${t('course.videoWatched')}</span><strong>${c.viewed}%</strong></div>
        <div class="track"><i style="width:${c.viewed}%"></i></div>
        ${c.kind==='lecture'?'':`<button class="button soft" data-plan="${c.id}">${t('course.planTime')}</button>`}</div>`:''}
    </section>
    <div class="map-layout">
      ${c.enrolled?`<section class="plan-panel panel"><div class="row-between"><h2>${recommendation}</h2>${remaining}</div>
        ${chosen?`<p>${tn('common.lessons',order.length)} · ${t('course.ofVideo',{time:duration(length)})}</p>
        ${startLink(chosen, t(chosen.result===false?'course.revisitLesson':chosen.position && !chosen.watched?'common.resumeLesson':'course.startNext'))}
        <ol class="mini-map">${order.map(l=>`<li><a href="#watch/${l.id}"><i>${number(l)}</i>${e(l.title)}</a></li>`).join('')}</ol>` : `<p>${tip}</p>`}
      </section>`:c.kind==='lecture'?`<section class="plan-panel panel"><h2>${t('lecture.start.title')}</h2><p>${t('lecture.start.text')}</p>
        <button class="button primary" data-enrol="${c.id}">${icon('play',16)}${t('lecture.start.go')}</button></section>`
      :`<section class="plan-panel panel"><h2>${t('course.yours.title')}</h2><p>${t('course.yours.text')}</p>
        <button class="button primary" data-plan="${c.id}">${t('common.buildPath')}</button>
        <button class="text-link" data-enrol="${c.id}">${t('course.startNoCheck')} ${icon('arrow',16)}</button></section>`}
      <section class="all-lessons">${head(t('course.allLessons'))}<ol class="lesson-list panel">
        ${c.lessons.map((l,i)=>{
          const status=lessonStatus(l), current=c.enrolled && l===chosen && status!=='revisit'
          const meta=l.result===false?t('course.meta.review'):l.watched?t('status.watched'):l.kind==='diagnostic'&&l.result?t('course.meta.passed'):l.seconds>0?t('status.progress'):''
          const length=status==='progress'?t('common.timeOf',{at:time(l.seconds),total:time(l.duration)}):time(l.duration)
          return `<li>${c.enrolled?`<a href="#watch/${l.id}">`:`<button data-start="${l.id}">`}
            <span class="number ${status==='revisit'?'revisit':current?'current':l.watched?'done':''}">${l.result===false?icon('replay',16):current?icon('play',14):l.watched?icon('check',16):i+1}</span>
            <span class="lesson-name">${e(l.title)}<small>${meta?meta+' · ':''}${length}</small></span>
            ${c.enrolled && c.path.includes(l.id)?`<span class="chip">${t('course.inPath')}</span>`:''}${icon('chevron',16)}
            ${c.enrolled?'</a>':'</button>'}</li>`
        }).join('')}</ol>
      </section>
    </div>`
}

export function profile(state) {
  const m = metrics(state)
  const hidden = coursesFor(state,state.hidden)
  function list(rows) {
    return rows.map(({lesson:l,topic,kind,correct,helped})=>{
      const ch=l.chapters[topic]
      return `<a href="#watch/${l.id}/${topic}" data-play>${icon(correct?'check':'replay',18)}
        <span>${e(ch.title)}<small>${e(l.title)} · ${t(kind==='later'?(helped?'profile.kind.laterHint':'profile.kind.later'):kind==='practice'?'quiz.openBook':'profile.kind.entry')} · ${time(ch.start)}</small></span>${icon('chevron',16)}</a>`
    }).join('')
  }
  function half(id, rows) {
    const good=rows.filter(r=>r.correct), missed=rows.filter(r=>!r.correct)
    // The count leads; the words around it follow each language's own order.
    const figure=t('results.passedOf',{n:'\u0001',total:m.tally[id].total}).replace('\u0001',`<b>${m.tally[id].passed}</b>`)
    return `<div class="half"><div class="half-head"><h2>${t('results.'+id)}</h2>
        <p class="figure">${figure}</p><p class="small-note">${t('results.'+id+'.text')}</p></div>
      <div class="half-body"><h3 class="half-label">${t('results.'+id)}</h3>
        ${rows.length?'':`<p class="small-note">${t('results.'+id+'.none')}</p>`}
        ${missed.length?`<section class="review-list"><h3>${t('profile.missed.title')}</h3>${list(missed)}</section>`:''}
        ${good.length?`<details class="review-list passed" ${missed.length?'':'open'}>
          <summary>${t('profile.passed',{n:good.length})}</summary>${list(good)}</details>`:''}
      </div></div>`
  }
  const setting = (title, text, body, attrs='class="setting"') => `<section ${attrs}><div><h2>${title}</h2><p class="small-note">${text}</p></div>${body}</section>`
  return `<div class="page-lead"><h1>${t('profile.title')}</h1>
      <p>${t(state.sample?'profile.sample':'profile.saved')}</p></div>
    <div class="profile-layout">
      ${m.courses.length?`<div class="watching"><span>${t('profile.watching',{n:m.watched,total:m.all.length,pct:m.pct})}</span>
        <div class="track"><i style="width:${m.pct}%"></i></div></div>`:
        `<p class="watching">${t('profile.empty')} ${mainLink('explore',t('common.exploreCourses'))}</p>`}
      ${dueNow(state,true)}
      <section class="pair panel">${half('helped',m.helped)}${half('own',m.own)}</section>
      ${answers(state.review)}
      ${setting(t('profile.settings'),t('profile.settings.text'),`<form class="panel preferences" id="preferences">
        <label class="field">${t('profile.name')}<input name="name" autocomplete="given-name" maxlength="36" value="${e(state.name)}" placeholder="${t('profile.namePlaceholder')}"></label>
        <fieldset><legend>${t('interests.title')}</legend>${interestChoices(state)}</fieldset>
        <label class="toggle"><input name="signals" type="checkbox" aria-describedby="signals-note" ${state.signals?'checked':''}><span>${t('profile.signals')}</span></label>
        <p class="small-note" id="signals-note">${t('profile.signalsNote')}</p>
        <button type="submit" class="button ${state.review.due.length?'soft':'primary'}">${t('profile.save')}</button>
      </form>`)}
      ${setting(t('suggest.hiddenTitle'),t('suggest.hiddenNote'),`<div class="panel hidden-list">${hidden.map(c=>`<div class="queued"><b>${e(c.title)}</b>
        <button type="button" class="text-link" data-restore="${c.id}">${t('suggest.restore')}</button></div>`).join('')}</div>`,
        `class="setting hidden-courses" ${hidden.length?'':'hidden'}`)}
      ${setting(t('profile.startFresh'),t('profile.startFresh.text'),
        `<div><button class="button danger" data-reset>${t(state.sample?'profile.startFresh':'profile.clear')}</button></div>`)}
    </div>`
}
