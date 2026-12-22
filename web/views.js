import { capital, courseArt, duration, escape as e, findLesson, icon,
  lessonStatus, owner, targetLesson, time } from './shared.js'
import { answers, dueNow } from './review.js'

const startLink = (l, label, cls='primary') =>
  `<a class="button ${cls}" data-play href="#watch/${l.id}${l.reviewTopic==null?'':'/'+l.reviewTopic}">${icon('play',19)}${label}</a>`
const mainLink = (to, label) => `<a class="text-link" href="#${to}">${label} ${icon('arrow',17)}</a>`
const head = (title, extra='') => `<div class="section-title"><h2>${title}</h2>${extra}</div>`

export function navbar(state, page) {
  const current = page === 'course' || page === 'charts' || page === 'watch' ? 'courses' : page
  const name = e(state.name || 'Learner')
  return `<div class="shell nav-inner">
    <a class="wordmark" href="#today" aria-label="Orbit home"><img src="/assets/art/mark.svg" alt="" width="39" height="39">Orbit</a>
    <nav aria-label="Main navigation">${[
      ['today','Dashboard','home'],['courses','My courses','library'],['explore','Explore','compass'],
    ].map(([route,label,glyph])=>`<a href="#${route}" ${current===route?'aria-current="page"':''}>${icon(glyph,18)}${label}</a>`).join('')}</nav>
    <div class="actions">
      <button class="search" data-search aria-label="Search courses and lessons" aria-keyshortcuts="Meta+k Control+k">${icon('search',19)}<span>Search</span><kbd>${/Mac|iPad|iPhone/.test(navigator.platform)?'⌘':'Ctrl '}K</kbd></button>
      <a class="avatar" href="#profile" aria-label="${name}’s learning profile" ${page==='profile'?'aria-current="page"':''}>${e(Array.from(state.name || 'L')[0].toUpperCase())}</a>
    </div></div>`
}

function metrics(state) {
  const courses = state.courses.filter(c=>c.enrolled)
  const all = courses.flatMap(c=>c.lessons)
  const seconds = all.reduce((n,l)=>n+l.seconds,0)
  const total = all.reduce((n,l)=>n+l.duration,0)
  const checks = all.flatMap(l=>l.checks.map(r=>({...r,lesson:l})))
  const correct = checks.filter(r=>r.correct)
  const missed = checks.filter(r=>!r.correct)
  return {courses, correct, missed, all, pct: total ? Math.floor(seconds*100/total) : 0,
    seconds, watched:all.filter(l=>l.watched).length}
}

function summary(m, large=false) {
  const rows = [
    ['layers','Lessons watched',m.all.length?m.watched+' <span>/ '+m.all.length+'</span>':'0','blue'],
    ['checkCircle','Checks passed',m.correct.length,'green'],
    ['replay','To revisit',m.missed.length,'gold'],
  ]
  const inside = `<div class="summary-title"><h2>Learning profile</h2>${large?'':icon('arrowUp',21)}</div>
    <div class="summary-inner"><div class="ring" aria-label="${m.pct}% of enrolled video watched">
      <svg viewBox="0 0 130 130" aria-hidden="true"><circle cx="65" cy="65" r="57" pathLength="100"/><circle class="arc" cx="65" cy="65" r="57" pathLength="100"
         stroke-dasharray="${m.pct} 100" stroke-linecap="${m.pct?'round':'butt'}"/></svg>
      <div><strong>${m.pct}<span>%</span></strong><span>Watched</span></div></div>
      <dl>${rows.map(([g,k,v,col])=>`<div><dt><i class="tone ${col}">${icon(g,17)}</i>${k}</dt><dd>${v}</dd></div>`).join('')}</dl></div>`
  return large ? `<section class="summary panel">${inside}</section>` :
    `<a class="summary panel" href="#profile">${inside}</a>`
}

function cover(c) {
  if (c.id !== 'sky') return courseArt(c,'big-cover')
  return `<div class="night-art" aria-hidden="true">
    <div class="moon-system"><div class="orbit orbit-outer"></div><div class="orbit orbit-inner"></div>
      <img src="/assets/art/moon.jpg" width="720" height="720" alt="">
      <svg viewBox="0 0 440 214" class="orbit-path"><ellipse cx="220" cy="107" rx="215" ry="65" fill="none" stroke="#ebf5ff" opacity=".54"/>
        <circle cx="53" cy="148" r="5.5" fill="#f5dfaf"/><circle cx="53" cy="148" r="10" fill="none" stroke="#f5dfaf" opacity=".47"/></svg>
    </div></div>`
}

export function interestChoices(state) {
  return `<div class="chips">${state.topics.map(t=>
    `<label><input type="checkbox" name="topics" value="${e(t)}" ${state.interests.includes(t)?'checked':''}><span>${icon('check',15)}${e(capital(t))}</span></label>`).join('')}</div>`
}

function feature(state, m) {
  let lesson = findLesson(state, state.resume)
  let course = lesson && owner(state,lesson.id)
  if (!lesson || !course.enrolled || !course.path.includes(lesson.id) || lesson.watched) {
    const c = course?.path.length ? course : m.courses.find(c=>c.path.length)
    if (c) { course=c; lesson=targetLesson(c) }
    else if (m.courses.length) {
      const c = m.courses.find(c=>c.fullPath.length) || course || m.courses[0]
      return `<section class="feature theme-${c.id}">${cover(c)}<div class="feature-copy">
        <div class="eyebrow">${c.fullPath.length?'Time for another session':'All caught up'}</div>
        <h2>${c.fullPath.length?'Set your next goal':'Find your next course'}</h2>
        <a class="button light" href="${c.fullPath.length?'#course/'+c.id:'#explore'}">${c.fullPath.length?'Plan my time':'Explore courses'} ${icon('arrow',18)}</a>
      </div></section>`
    }
  }
  if (!lesson) {
    const first=state.interests.length && state.courses.find(c=>c.id===state.picks[0])
    const c=first || state.courses[0]
    const edit=`<button class="${first?'starter-link':'button light'}" data-interests>${icon('sliders',18)}${first?'Edit interests':'Choose interests'}</button>`
    const open=`<a class="${first?'button light':'starter-link'}" href="${first?'#course/'+c.id:'#explore'}">${first?'View course':'Explore courses'} ${icon('arrow',17)}</a>`
    return `<section class="feature starter theme-${c.id}">${cover(c)}
      <div class="feature-copy"><div class="eyebrow">${first?'A place to start':'Start here'}</div>
      <h2>${first?e(c.title):'What would you like to learn?'}</h2>
      ${first?`<p>${e(c.reason)}</p>`:''}
      <div class="starter-actions">${first?open+edit:edit+open}</div></div></section>`
  }
  const number = course.lessons.indexOf(lesson)+1
  const at = lesson.reviewTopic!=null ? lesson.chapters[lesson.reviewTopic].start :
    lesson.position >= lesson.duration - .2 ? 0 : lesson.position
  return `<section class="feature theme-${course.id}">${cover(course)}
    <div class="feature-copy">
      <div class="eyebrow"><i class="pulse"></i>Continue learning</div>
      <h2>${e(lesson.title)}</h2>
      <a class="lesson-byline" href="#course/${course.id}">${e(course.title)} <span>·</span> Lesson ${number} of ${course.lessons.length}</a>
      <div class="feature-controls">${startLink(lesson, lesson.result===false ? 'Review lesson' : at ? 'Resume lesson' : 'Start lesson','light')}
        <div class="play-position"><div class="track"><i style="width:${at/lesson.duration*100}%"></i></div><span>${time(at)} <i>/</i> ${time(lesson.duration)}</span></div>
      </div></div></section>`
}

function card(c, pitch=false) {
  const next = targetLesson(c)
  const label = next ? `${next.result===false ? 'Revisit' : 'Next'} · ${e(next.title)}` :
    c.fullPath.length ? 'Plan another session' : 'Your path is complete'
  return `<a class="course-card" href="#course/${c.id}">
    <div class="card-art">${courseArt(c)}<span class="duration">${icon('clock',14)} ${time(c.duration)}</span></div>
    <div class="card-info"><div class="card-heading"><h3>${e(c.title)}</h3>${!pitch && c.enrolled?`<strong>${c.viewed}%</strong>`:icon('arrowUp',18)}</div>
    ${!pitch && c.enrolled?`<div class="segments" aria-hidden="true">${c.lessons.map(l=>`<div class="track" style="flex:${l.duration}"><i style="width:${Math.min(l.seconds/l.duration,1)*100}%"></i></div>`).join('')}</div>
      <p class="card-next">${label}</p>`:
      `<p>${e(c.reason || c.description)}</p><span class="card-label">${c.enrolled?'Enrolled':c.lessons.length+' lessons'}</span>`}
    </div></a>`
}

function suggestion(c) {
  return `<div class="suggestion">${card(c,true)}
    <button class="hide-pick" data-hide="${c.id}" aria-label="Hide ${e(c.title)} from suggestions">
      ${icon('close',14)} Hide</button></div>`
}

function hiddenCourses(state) {
  return `<section class="hidden-courses panel" ${state.hidden.length?'':'hidden'}>
    <h2>Hidden suggestions</h2><p class="small-note">These courses are still available in Explore.</p>
    ${state.hidden.map(id=>`<div class="queued"><b>${e(state.courses.find(c=>c.id===id).title)}</b>
      <button type="button" class="text-link" data-restore="${id}">Restore ${icon('plus',16)}</button></div>`).join('')}
  </section>`
}

export function today(state) {
  const m = metrics(state)
  const ranked = state.nextCourses?.map(id=>m.courses.find(c=>c.id===id)).filter(Boolean) || []
  const dashboardCourses = ranked.length ? ranked : m.courses.slice(0,3)
  const name = state.name ? ', '+e(state.name.split(/\s+/)[0]) : ''
  const greeting = m.courses.length ? 'Welcome back' : 'Welcome'
  const featured=!m.courses.length && state.interests.length && state.picks.length
  const picks = state.picks.slice(featured?1:0).map(id=>state.courses.find(c=>c.id===id))
  if(featured)picks.push(...state.courses.filter(c=>!state.picks.includes(c.id) && !state.hidden.includes(c.id)))
  return `<div class="welcome"><h1>${greeting}${name}</h1>
      <time>${new Date().toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long'})}</time></div>
    <div class="overview">${feature(state,m)}${summary(m)}</div>
    ${dueNow(state)}
    ${m.courses.length?`<section class="collection">${head('My courses',mainLink('courses','View all'))}
      ${ranked.length?`<details class="course-order"><summary>${icon('info',16)} Why this order?</summary>
        <p>Orbit uses the order you watched lessons and the time between visits. Each course keeps its own plan.
          <a href="#profile">Manage activity in your profile</a></p></details>`:''}
      <div class="grid">${dashboardCourses.map(c=>card(c)).join('')}</div></section>`:''}
    ${picks.length?`<section class="collection">${head(featured?'More courses':m.courses.length?'Recommended for you':'Explore courses',mainLink('explore','Browse all'))}
      <div class="grid">${picks.map(suggestion).join('')}</div></section>`:''}
    ${state.hidden.length?`<a class="text-link manage-hidden" href="#profile">Manage hidden suggestions (${state.hidden.length})</a>`:''}`
}

export function library(state, explore) {
  const m = metrics(state)
  const picks = state.picks.map(id=>state.courses.find(c=>c.id===id))
  const rest = state.courses.filter(c=>!state.picks.includes(c.id))
  const grid = cs => `<div class="grid">${cs.map(c=>card(c,explore)).join('')}</div>`
  if (explore) return `<div class="page-lead"><h1>Explore</h1>
    <p>Choose a course, then set a pace that works for you.</p></div>
    ${picks.length?`<section>${head(state.interests.length||m.courses.length?'For you':'Places to start',mainLink('profile','Edit interests'))}<div class="grid">${picks.map(suggestion).join('')}</div></section>`:''}
    ${rest.length?`<section class="collection">${head(!picks.length?'All courses':rest.every(c=>c.enrolled)?'Already in your courses':'More courses')}${grid(rest)}</section>`:''}`
  return `<div class="page-lead"><h1>My courses</h1><p>${m.courses.length?'Open a course to see your path and pick a lesson.':'You haven’t joined a course yet.'}</p></div>
    ${grid(m.courses)}<a class="button soft after-grid" href="#explore">${icon('plus',18)}Explore courses</a>`
}

export function courseView(state,c) {
  const chosen = targetLesson(c)
  const order = c.path.map(id=>findLesson(state,id))
  const recommendation = c.budget===null ? 'Suggested path' : 'This session'
  const length = order.reduce((n,l)=>n+l.duration,0)
  const remaining = c.remaining === null ? '' : `<span>${duration(c.remaining)} remaining</span>`
  const tip = c.fullPath.length ? 'No remaining lesson fits this session. Change your time or open any lesson below.' :
    'You’ve covered the suggested path. Every lesson is still available for review.'
  const back = c.enrolled ? 'courses' : 'explore'
  return `<a class="back" href="#${back}">${icon('back',17)}${c.enrolled?'My courses':'Explore'}</a>
    <div class="map-layout"><section class="map-intro panel">${courseArt(c)}
      <div class="inset"><h1>${e(c.title)}</h1><p>${e(c.description)}</p>
        <div class="facts">${icon('layers',17)} ${c.lessons.length} lessons <i>·</i> ${icon('clock',17)} ${duration(c.duration)}</div>
        ${c.enrolled?`<div class="row-between"><span>Video watched</span><strong>${c.viewed}%</strong></div>
          <div class="track"><i style="width:${c.viewed}%"></i></div>`:''}
        <button class="button ${c.enrolled?'soft':'primary'} wide" data-plan="${c.id}">${icon(c.enrolled?'timer':'map',18)} ${c.enrolled?'Plan my time':'Build my path'}</button>
        ${!c.enrolled?`<button class="button plain wide" data-enrol="${c.id}">Start without a check ${icon('arrow',18)}</button>`:''}
      </div></section>
      <div class="map-content">
        ${c.enrolled?`<section class="plan-panel"><div class="row-between"><h2>${recommendation}</h2>${remaining}</div>
          ${chosen?`<p>${order.length} ${order.length===1?'lesson':'lessons'} · ${duration(length)} of video</p>
          <ol class="mini-map">${order.map((l,i)=>`<li><a href="#watch/${l.id}"><i>${i+1}</i>${e(l.title)}</a></li>`).join('')}</ol>
          ${startLink(chosen, chosen.result===false?'Revisit lesson':chosen.position && !chosen.watched?'Resume lesson':'Start next lesson')}` : `<p>${tip}</p>`}
        </section>`:`<section class="plan-panel"><h2>Make this course yours</h2><p>Choose how much time you have. A short, optional check helps you decide what to skip. You can come back to any lesson.</p></section>`}
        ${c.id==='data'?`<section class="chart-entry panel">
          <div><h2>Chart practice</h2><p class="chart-note">Move the axis, explain a trend or decide which training centre gets a grant.</p></div>
          ${c.enrolled?'<a href="#charts" class="button primary">Open practice</a>':'<button class="button primary" data-join-charts>Join and practise</button>'}
        </section>`:''}
        <section class="all-lessons">${head('All lessons')}<ol class="lesson-list">
          ${c.lessons.map((l,i)=>{
            const status=lessonStatus(l)
            const meta=l.result===false?'Suggested review':l.watched?'Watched':l.kind==='diagnostic'&&l.result?'Passed the entry check':l.seconds>0?'In progress':''
            return `<li>${c.enrolled?`<a href="#watch/${l.id}">`:`<button data-start="${l.id}">`}
              <span class="number ${status==='Revisit'?'revisit':l.watched?'done':''}">${l.result===false?icon('replay',18):l.watched?icon('check',18):i+1}</span>
              <span class="lesson-name">${e(l.title)}<small>${meta?meta+' · ':''}${time(l.duration)}</small></span>${icon('chevron',18)}
              ${c.enrolled?'</a>':'</button>'}</li>`
          }).join('')}</ol>
        </section>
      </div>
    </div>`
}

export function profile(state) {
  const m = metrics(state)
  function list(rows) {
    return rows.map(({lesson:l,topic,kind,correct})=>{
      const ch=l.chapters[topic]
      return `<a href="#watch/${l.id}/${topic}" data-play>${icon(correct?'checkCircle':'replay',19)}
        <span>${e(ch.title)}<small>${e(l.title)} · ${kind==='later'?'Later review':kind==='practice'?'Open-book check':'Entry check'} · ${time(ch.start)}</small></span>${icon('chevron',16)}</a>`
    }).join('')
  }
  return `<div class="page-lead"><h1>Your learning profile</h1>
      <p>${state.sample?'You’re using a sample profile. Start fresh below to use your own progress.':'Your progress is saved in this browser on this device.'}</p></div>
    <div class="profile-layout"><div>${summary(m,true)}
      <p class="small-note">A lesson counts as watched at 90%. Each second counts once. Each topic has one current result. Answering the same question again won’t change it.</p>
      ${dueNow(state,true)}
      ${answers(state.review)}
      ${m.missed.length?`<section class="panel review-list"><h2>Worth another look</h2>
        <p class="small-note">Replay a topic, then try a different question on it.</p>${list(m.missed)}</section>`:''}
      ${m.correct.length?`<details class="panel review-list passed" ${m.missed.length?'':'open'}>
        <summary>Checks you passed (${m.correct.length})</summary>${list(m.correct)}</details>`:''}
      <button class="text-link danger" data-reset>${state.sample?'Start fresh':'Clear learning history'}</button>
    </div>
    <div><form class="panel preferences" id="preferences">
      <h2>Personalise your courses</h2>
      <label class="field">Name<input name="name" autocomplete="given-name" maxlength="36" value="${e(state.name)}" placeholder="Your name"></label>
      <fieldset><legend>What interests you?</legend>${interestChoices(state)}</fieldset>
      <label class="toggle"><input name="signals" type="checkbox" ${state.signals?'checked':''}><span>Use viewing history and time between visits to tailor suggestions</span></label>
      <p>Replays, transcripts and requests for help can guide suggestions. Turning this off clears these events. Your courses, time limits, answers and video progress stay saved.</p>
      <button type="submit" class="button primary">Save changes</button>
    </form>${hiddenCourses(state)}</div></div>`
}
