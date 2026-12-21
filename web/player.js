import { $, $$, api, busy, chip, escape as e, findLesson, icon, lessonStatus,
  modal, modalTitle, option, owner, segments, strip, time, toast } from './shared.js'
import { bindControls, shortcuts, stageHTML } from './controls.js'
import { lang, t, tn } from './i18n.js'

const narrow = () => matchMedia('(max-width: 1023px)').matches
const range = ch => t('common.range',{from:time(ch.start),to:time(ch.end)})
// Text the server sent in a language other than the page's is marked, and says so once.
const said = item => item.lang ? `lang="${item.lang}"` : ''
const foreign = item => item.lang==='en' && lang()!=='en' ? `<p class="helper">${t('content.inEnglish')}</p>` : ''

function layout(course,lesson) {
  const lecture=course.kind==='lecture'
  // A lecture keeps its recording's captions. They may not exist in the page's language.
  const spoken=lecture && lesson.captions[lang()] ? lang() : 'en'
  return `<div class="watch-top">
    <a class="back" href="#course/${course.id}">${icon('back',16)}${e(course.title)}</a>
    <button class="text-link keys" data-keys>${t('keys.title')}</button></div>
    <div class="lesson-head"><p>${t('common.lessonOf',{n:course.lessons.indexOf(lesson)+1,total:course.lessons.length})}${lecture?` · ${e(course.source.name)} · ${e(course.source.licence)}`:''}</p>
      <h1>${e(lesson.title)}</h1></div>
    <div class="studio">
    <article class="screen">${stageHTML(lesson,`/assets/art/${course.kind==='lecture'?'stars':course.id}.svg`)}
      <div class="pause-tools">
        <span class="pause-note"></span><div class="pause-options">
          <button class="button soft" data-quiz>${t('practice.test')}</button>
          <button class="button soft" data-topics>${t('practice.explain')}</button>
        </div>
      </div>
      <div class="lesson-foot"><div class="foot-meta"><span class="watch-stats"></span>
        <button class="text-link" data-credits>${t('credits.title')}</button></div>
      ${lecture?`<p class="credit-line" lang="en">${e(lesson.credit)}</p>`:''}
      <p role="alert" class="save-error" hidden></p>
      <div class="pending-review"></div></div>
    </article>
    <aside class="side panel" aria-label="${t('player.tools')}">
      <div class="tabs" role="tablist" aria-label="${t('player.tabs')}">
        ${['map','transcript','practice'].map(tab=>
          `<button role="tab" id="tab-${tab}" aria-selected="${tab==='map'}" tabindex="${tab==='map'?0:-1}"
            aria-controls="pane-${tab}" data-tab="${tab}">${t('player.tab.'+tab)}</button>`).join('')}
      </div>
      <section class="tab-panel" role="tabpanel" id="pane-map" aria-labelledby="tab-map"></section>
      <section class="tab-panel" role="tabpanel" id="pane-transcript" aria-labelledby="tab-transcript" hidden>
        <div class="row-between"><h2>${t('player.tab.transcript')}</h2>
          <button class="text-link" data-find-here hidden>${t('player.searchSoFar')}</button></div>
        <p class="helper">${t(lecture?'lecture.transcriptHelp':'player.transcriptHelp')}</p>
        ${lecture && spoken!==lang()?`<p class="helper caption-note">${t('lecture.captionsEnglish')}</p>`:''}
        ${lecture?`<details class="parts"><summary>${tn('lecture.sections',lesson.chapters.length)}${icon('down',16)}</summary><ol>
          ${lesson.chapters.map(ch=>`<li><button data-jump="${ch.start}" data-part><time>${time(ch.start)}</time>
            <span>${e(ch.title)}<small></small></span></button></li>`).join('')}</ol></details>`:''}
        <ol class="transcript-lines" ${lecture?`lang="${spoken}"`:''}>
          ${lesson.chapters.map((ch,i)=>`<li><button data-jump="${ch.start}" data-cue="${i}">
            <time>${time(ch.start)}</time><b>${e(ch.title)}</b><span>${e(ch.text)}</span></button></li>`).join('')}</ol>
      </section>
      <section class="tab-panel" role="tabpanel" id="pane-practice" aria-labelledby="tab-practice" hidden></section>
    </aside></div>`
}

function mapBody(course,id) {
  const mins=course.remaining
  return `<h2>${e(course.title)}</h2>
    <div class="map-caption">${segments(course)}<span>${t('player.lessonsWatched',{n:course.lessons.filter(l=>l.watched).length,total:course.lessons.length})}</span></div>
    <ol class="chapter-list">
      ${course.lessons.map((l,i)=>{
        const current=l.id===id
        const done=l.watched && l.result!==false
        const label=lessonStatus(l)
        return `<li class="${current?'current':''}">
          <a href="#watch/${l.id}" ${current?'aria-current="step"':''}>
          <i class="number ${current?'current':done?'done':l.result===false?'revisit':''}">${current?icon('play',14):done?icon('check',16):l.result===false?icon('replay',16):i+1}</i>
          <span>${e(l.title)}<small>${time(l.duration)} ${current?'· '+t('player.currentLesson'):label==='new'?'':'· '+t('status.'+label)}</small></span>
          </a></li>`
      }).join('')}
    </ol>
    <a href="#course/${course.id}" class="map-footer">${mins===null?t('course.planTime'):t('player.leftInSession',{time:time(mins)})} ${icon('chevron',16)}</a>`
}

export function mountPlayer(root,state,id,autoplay,updateState,section=null,start=null) {
  const lifetime = new AbortController()
  const {signal}=lifetime
  const lesson=findLesson(state,id)
  const course=owner(state,id)
  const lecture=course.kind==='lecture'
  const origin=lecture?`<p class="origin">${chip('','check',t('lecture.origin'))}</p>`:''
  // A lecture's transcript lines, one per caption cue, once the caption file has loaded.
  let lines=null, starts=[], liveLine=-1, hold=0
  const index=course.lessons.indexOf(lesson)
  let control, pending=[], sending=Promise.resolve(), liveTab='map', saveBlocked=false, reviewKey=''
  let practice='', ticket=0, at=0, lastRank='', drawKey='', lastStatus='', draft=null
  // The explanation on screen, and the answered question it was opened from.
  let shown=null, resume=null
  root.innerHTML=layout(course,lesson)
  const video=$('#film',root)
  const practicePanel=$('#pane-practice',root)
  const stage=$('#stage',root)
  const map=$('#pane-map',root)
  const button=$('.peek-button',root)
  const details=$('#peek-details',root)

  const finished=sec=>lesson.chapters.filter(ch=>ch.end<=sec)
  const tabNode=name=>$('[data-tab="'+name+'"]',root)
  function upcoming() {
    const idx=course.path.indexOf(id)
    if (idx>=0) return course.lessons.find(l=>l.id===course.path[idx+1])
    return course.lessons.find(l=>l.id===course.path[0])
  }
  function refresh() {
    const watched=course.lessons.reduce((n,l)=>n+l.seconds,0)
    course.viewed=Math.min(100,Math.floor(100*watched/course.duration))
    const after=upcoming()
    const rank=[course.viewed,course.remaining,...course.path,lessonStatus(lesson)].join(',')
    if(rank!==lastRank) {
      lastRank=rank
      map.innerHTML=mapBody(course,id)
      $('.ctrl-next',stage).disabled=!after
      $('.ctrl-next',stage).title=after?t('controls.next')+' · '+after.title+' (Shift+N)':t('player.endOfPath')
      button.innerHTML=`${t('player.course',{pct:course.viewed})} ${icon('down',14)}`
      details.innerHTML=`<strong>${e(course.title)}</strong><div class="track"><i style="width:${course.viewed}%"></i></div>
        ${after?`<a href="#watch/${after.id}"><small>${t('player.upNext',{time:time(after.duration)})}</small>${e(after.title)} ${icon('chevron',14)}</a>`:
        `<a href="#course/${course.id}">${t('player.seeMap')} ${icon('chevron',14)}</a>`}`
    }
    const meta=t('player.watchedOf',{at:time(lesson.seconds),total:time(lesson.duration)})
    if(meta!==lastStatus){$('.watch-stats',root).textContent=meta;lastStatus=meta}
    const reviews=lesson.checks.filter(c=>!c.correct)
    const reviewState=JSON.stringify([lesson.watched,reviews])
    if(reviewKey!==reviewState) {
      reviewKey=reviewState
      $('.pending-review',root).innerHTML=reviews.map(c=>{
        const ch=lesson.chapters[c.topic]
        return `<div class="review-hint"><b>${t('status.revisit')} · ${e(ch.title)}</b>
          <p>${t(c.single?(lesson.watched?'player.revisit.singleNow':'player.revisit.singleWatching'):!c.canFinish?'player.revisit.watch':lesson.watched?'player.revisit.finishNow':'player.revisit.finishWatching')}</p>
          <div class="review-tools"><button class="text-link" data-jump="${ch.start}">${icon('replay',16)}${t('common.replayFrom',{time:time(ch.start)})}</button>
          ${c.canFinish && lesson.watched?`<button class="text-link" data-finish="${c.topic}">${t(c.single?'player.markReviewed':'player.finishReview')}</button>`:''}</div></div>`
      }).join('')
    }
  }
  function sync(next) {
    const c=next.courses.find(other=>other.id===course.id)
    const l=c.lessons.find(other=>other.id===id)
    Object.assign(lesson,l)
    Object.assign(course,c,{lessons:c.lessons.map(other=>other.id===id?lesson:other)})
    updateState(next)
    refresh()
  }
  function event(type,value) {
    if(state.signals && Number.isFinite(value)) {
      pending.push({type,value})
      pending=pending.slice(-32)
    }
  }
  function packet() {
    const ranges=[]
    for(let i=0;i<video.played.length && i<100;i++)ranges.push([video.played.start(i),video.played.end(i)])
    return {lesson:id,position:Math.min(video.currentTime || 0,lesson.duration),ranges,events:pending.splice(0)}
  }
  function save() {
    if(!video.readyState || saveBlocked || video.error)return sending
    const batch=packet()
    sending=sending.then(async()=>{
      if(saveBlocked)return
      const changed=await api('view',batch,{keepalive:true})
      lesson.position=changed.position
      lesson.seconds=changed.seconds
      lesson.watched=changed.watched
      Object.assign(course,{path:changed.path,fullPath:changed.fullPath,remaining:changed.remaining})
      if(!signal.aborted)refresh()
    }).catch(err=>{
      if(signal.aborted)return
      if(err.status>=400 && err.status<500 && err.status!==429){
        saveBlocked=true
        const error=$('.save-error',root)
        error.textContent=err.message
        error.hidden=false
      }else toast(t('player.notSaved'))
    })
    return sending
  }
  // Move only the list, never the page, and leave it alone while the learner is scrolling it.
  function centre(b) {
    const list=b.parentNode.parentNode
    list.scrollTop+=b.getBoundingClientRect().top-list.getBoundingClientRect().top-list.clientHeight/3
  }
  function follow(sec) {
    const n=starts.findLastIndex(s=>s<=sec+.05)
    if(n===liveLine)return
    lines[liveLine]?.setAttribute('aria-current','false')
    liveLine=n
    if(!lines[n])return
    lines[n].setAttribute('aria-current','true')
    if(liveTab==='transcript' && Date.now()>hold)centre(lines[n])
  }
  function buildCues(track) {
    const cues=[...(track.cues || [])]
    if(!cues.length)return
    const list=$('.transcript-lines',root)
    let part=0
    list.classList.add('cues')
    list.innerHTML=cues.map((cue,n)=>{
      let head=''
      for(;part<lesson.chapters.length && lesson.chapters[part].start<=cue.startTime;part++){
        const ch=lesson.chapters[part]
        head+=`<li class="part"><button data-jump="${ch.start}" data-part><time>${time(ch.start)}</time><b>${e(ch.title)}</b></button></li>`
      }
      return head+`<li><button data-jump="${cue.startTime}" data-cue="${n}"><time>${time(cue.startTime)}</time>
        <span>${e(cue.text.replace(/<[^>]*>/g,'').replace(/\s+/g,' '))}</span></button></li>`
    }).join('')
    lines=$$('[data-cue]',list)
    starts=cues.map(cue=>cue.startTime)
    for(const name of ['wheel','touchmove','keydown'])list.addEventListener(name,()=>{hold=Date.now()+5000},{signal,passive:true})
    follow(at)
  }
  function updateTime(sec) {
    at=sec
    if(lines)follow(sec)
    const count=finished(at).length
    const key=[count,video.paused,video.ended,video.paused?Math.floor(sec):''].join()
    if (drawKey===key)return
    drawKey=key
    const paused=video.paused
    const enabled=count>0
    $('[data-find-here]',root).hidden=!enabled
    $('.pause-note',root).textContent=!enabled?t('player.opensAt',{time:time(lesson.chapters[0].end)}):
      !paused?t('player.pauseToPractise'):video.ended?t('player.finished'):t('player.pausedAt',{time:time(at)})
    for(const b of $$('.pause-options button',root))b.disabled=!enabled
    if(!lines)$$('.transcript-lines button',root).forEach((b,i)=>b.setAttribute('aria-current',
      i===Math.min(count,lesson.chapters.length-1)?'true':'false'))
    // The practice gate, section by section.
    $$('.parts small',root).forEach((note,i)=>{
      const some=lesson.sections?.[i], ready=!some || some.quiz || some.explain
      note.textContent=i>=count?t('player.opensAt',{time:time(lesson.chapters[i].end)}):t(ready?'lecture.practiceOpen':'lecture.notApproved')
    })
    if(!practice)practiceHome()
  }
  function tab(name,focus=false) {
    liveTab=name
    $$('[data-tab]',root).forEach(b=>{
      const active=b.dataset.tab===name
      b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1
      $('#pane-'+b.dataset.tab,root).hidden=!active
    })
    if(focus)tabNode(name).focus()
    if(name==='transcript'){
      event('transcript',Math.min(at,lesson.duration-.01))
      // Only the list inside the panel moves; on a phone the page stays where the learner tapped.
      if(lines){if(lines[liveLine])centre(lines[liveLine])}
      else if(!narrow())$('.transcript-lines [aria-current=true]',root)?.scrollIntoView({block:'nearest'})
    }
    if(name==='practice'&&!practice)practiceHome()
  }
  function reveal() {
    tab('practice')
    if(narrow() || root.classList.contains('theatre')){
      $('.side',root).scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'nearest'})
    }
  }
  function practiceHome() {
    const enabled=finished(at).length>0
    const existing=$('.practice-menu [data-quiz]',practicePanel)
    if(existing && existing.disabled===!enabled)return
    practicePanel.innerHTML=`<h2>${t('practice.title')}</h2>
      <p class="helper">${enabled?t('practice.ready'):t('practice.wait',{time:time(lesson.chapters[0].end)})}</p>
      <div class="practice-menu"><button class="button primary" data-quiz ${enabled?'':'disabled'}>${t('practice.test')}</button>
        <button class="button soft" data-topics ${enabled?'':'disabled'}>${t('practice.explain')}</button></div>`
  }
  function pausedAt() {
    video.pause()
    return Math.min(video.currentTime,lesson.duration)
  }
  function returnToQuestion() {
    if(!draft || signal.aborted)return false
    ticket++
    practice='quiz'
    practicePanel.replaceChildren(...draft)
    draft=null
    reveal()
    $('.question',practicePanel).focus({preventScroll:true})
    return true
  }
  // Leave an explanation (or its loading or error line) for the state it was opened from.
  function leave() {
    shown=null
    if(returnToQuestion())return
    ticket++
    if(resume){
      practice='result'
      practicePanel.replaceChildren(...resume)
      resume=null
      $('[data-explain]',practicePanel)?.focus({preventScroll:true})
      return
    }
    practice=''
    practiceHome()
    if(liveTab==='practice')$('[data-topics]',practicePanel).focus({preventScroll:true})
  }
  // A lecture lists every section, so the learner picks one for a question as well as for an explanation.
  function topics(kind='explain',fresh=false) {
    const sec=pausedAt()
    const list=finished(sec)
    if(!list.length)return
    if($('[data-submit][aria-busy=true]',practicePanel))return
    // Detach the live controls. Their selection, submit handler and original
    // pause limit must survive an explanation or a cancelled request.
    if(practice==='quiz')draft=[...practicePanel.childNodes]
    ticket++
    practice='topics'
    resume=shown=null
    const open=i=>i<list.length
    // Only what the teacher has approved is offered.
    const ready=i=>lesson.sections?.[i]?.[kind]!==false
    const mark=ticket
    practicePanel.innerHTML=`<h2>${t('practice.whichTopic')}</h2>
      <p class="helper">${t('practice.reachedBy',{time:time(sec)})}</p>
      <div class="practice-menu">${(lecture?lesson.chapters:list).map((ch,i)=>`<button class="topic" ${kind==='quiz'?'data-prepared':'data-explain'}="${i}" data-at="${sec}" ${open(i)&&ready(i)?'':'disabled'}><span>
        ${e(ch.title)}<small>${!open(i)?t('player.opensAt',{time:time(ch.end)}):ready(i)?range(ch):t('lecture.notApproved')}</small></span>${icon('chevron',16)}</button>`).join('')}</div>
      <button class="text-link" ${kind==='quiz'?'data-topics':'data-quiz'}>${t(draft?'practice.backToQuestion':kind==='quiz'?'practice.explain':'practice.testInstead')}</button>`
    reveal()
    $('.topic:enabled',practicePanel)?.focus({preventScroll:true})
    // A teacher may have approved or withdrawn something since this page loaded.
    if(lecture && !fresh)api('state',undefined,{signal}).then(next=>{
      const before=JSON.stringify(lesson.sections)
      sync(next)
      if(mark===ticket && practice==='topics' && JSON.stringify(lesson.sections)!==before)topics(kind,true)
    }).catch(()=>{})
  }
  function renderQuiz(item,sec) {
    practice='quiz'
    resume=shown=null
    practicePanel.innerHTML=`<div class="question-intro"><span>${t(item.live?'quiz.extra':item.followUp?'quiz.followUp':'quiz.openBook')}</span><small>${t('quiz.upTo',{time:time(sec)})}</small></div>
      ${origin}${foreign(item)}<h2 class="question" tabindex="-1" ${said(item)}>${e(item.question)}</h2>
      <div class="option-list" ${said(item)}>${item.choices.map((answer,i)=>option('data-option',i,answer)).join('')}</div>
      <div class="feedback" aria-live="polite"></div>
      <div class="pane-actions"><button class="button primary wide" data-submit disabled>${t('common.checkAnswer')}</button></div>
      <div class="quiz-footer">${t(item.live?'quiz.footer.live':item.counts?'quiz.footer.counts':'quiz.footer.practice')}</div>
      ${item.live?`<button class="text-link alternate" data-prepared="${item.topic}" data-at="${sec}">${t('quiz.returnToCourse')}</button>`:''}`
    const submit=$('[data-submit]',practicePanel)
    let selected
    const choices=$$('[data-option]',practicePanel)
    choices.forEach((choice,i)=>choice.onclick=()=>{
      selected=i
      choices.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)))
      submit.disabled=false
    })
    submit.onclick=()=>busy(submit,async()=>{
      const choice=selected
      choices.forEach(b=>b.disabled=true)
      let result
      try {
        result=await api('check',{id:item.id,choice})
      }catch(err){choices.forEach(b=>b.disabled=false);throw err}
      if(signal.aborted)return
      sync(result.state)
      if(!submit.isConnected)return
      practice='result'
      // The letters stay, so "Why C works" still points at something.
      const mark=(n,cls,kind,glyph,words)=>{
        choices[n].classList.add(cls)
        choices[n].querySelector('span').insertAdjacentHTML('beforeend',chip(kind,glyph,t(words)))
      }
      if(result.correct)mark(choice,'correct','pass','check','quiz.yoursCorrect')
      else {
        mark(result.answer,'correct','pass','check','quiz.correctAnswer')
        mark(choice,'wrong','warn','replay','quiz.yourAnswer')
      }
      submit.parentNode.remove()
      if(result.counts)$('.quiz-footer',practicePanel).remove()
      else if(item.counts)$('.quiz-footer',practicePanel).textContent=t('quiz.alreadyChecked')
      const from=result.evidence?.start??item.start
      const cited=lesson.chapters.findIndex(ch=>ch.start===from)
      $('.feedback',practicePanel).innerHTML=`<div class="result ${result.correct?'pass':''}">
        <p class="verdict" tabindex="-1">${result.correct?chip('pass','check',t('status.passed')):chip('warn','replay',t('profile.missed.title'))}</p>
        ${result.choiceFeedback?`<p class="chosen-note" ${said(result)}>${e(result.choiceFeedback)}</p>`:''}
        ${result.correct?'':`<p><b>${t('quiz.why',{letter:String.fromCharCode(65+result.answer)})}</b></p>`}
        <p ${said(result)}>${e(result.explanation)}</p>
        <blockquote ${said(result)}>“${e(result.quote)}”</blockquote>
        ${strip(lesson,at,cited)}
        <div class="moment-row"><span>${cited<0?time(from):range(lesson.chapters[cited])}</span>
          <button class="text-link" data-jump="${from}">${icon('replay',16)}${t('common.replayFrom',{time:time(from)})}</button></div>
      </div>
      <div class="practice-menu">
        ${result.counts&&!result.correct&&result.canRetry?`<button class="button primary" data-prepared="${item.topic}" data-at="${sec}">${t('quiz.tryDifferent')}</button>`:''}
        ${lesson.sections?.[item.topic]?.explain===false?`<p class="helper">${t('lecture.explainNotApproved')}</p>`
          :`<button class="button soft" data-explain="${item.topic}" data-at="${sec}">${t('quiz.explainIdea')}</button>`}
        ${item.canCreate?`<button class="button soft" data-another="${item.topic}" data-at="${sec}">${t('quiz.newAi')}</button>`:''}
        <button class="text-link" data-home>${t('practice.back')}</button></div>`
      $('.verdict',practicePanel).focus()
    })
    $('.question',practicePanel).focus({preventScroll:true})
  }
  // The explanation sits in the study panel, so the paused lesson stays on screen beside it.
  function showExplanation(item,sec) {
    pausedAt()
    practice='explanation'
    shown={item,sec}
    const ch=lesson.chapters[item.topic]
    // The rendered clip cannot draw Devanagari, and a lecture has none.
    const clip=lang()==='en' && course.kind!=='lecture' && (item.video || !item.live)
    practicePanel.innerHTML=`<section class="explanation-dialog" aria-labelledby="explain-title">
      <div class="question-intro"><span>${t('explain.label')}</span><small>${range(ch)}</small></div>
      <h2 class="question" id="explain-title" tabindex="-1">${e(item.title)}</h2>${origin}${foreign(item)}
      ${item.fallback?`<p class="helper" role="status">${t('explain.fallback')}</p>`:''}
      <div class="explain-media">${item.image?`<img class="still" src="${e(item.image)}" width="1152" height="648" alt="${e(item.visual)}">`:''}</div>
      ${clip?`<button class="button soft" data-clip>${icon('play',16)}${t('explain.playClip')}</button>`:''}
      <ol class="beats" ${said(item)}>${item.steps.map((s,i)=>`<li><b>${t('explain.step.'+i)}</b><span>${e(s)}</span></li>`).join('')}</ol>
      <details class="source-note" open><summary>${t(item.live?'explain.newAi':'explain.guided')} · ${t('explain.evidenceAt',{time:time(item.start)})}</summary>
        <p ${said(item)}>“${e(item.quote)}”</p>
        ${strip(lesson,at,item.topic)}
        <div class="moment-row"><span>${range(ch)}</span>
          <button class="text-link" data-source>${icon('replay',16)}${t('explain.replayPart')}</button></div></details>
      ${item.live?`<p class="quiz-footer">${t('explain.aiNote')}</p>`:''}
      <div class="pane-actions"><button class="button primary" data-close>${t(draft?'practice.backToQuestion':resume?'explain.backToAnswer':'explain.backToLesson')}</button>
        ${item.canCreate?`<button class="text-link alternate" data-more>${t('explain.newAi')}</button>`:''}</div>
    </section>`
    reveal()
    $('#explain-title',practicePanel).focus({preventScroll:true})
  }
  // The 18-second clip is made only when the learner asks for it, so the step cards never wait on it.
  async function playClip(b) {
    const {item,sec}=shown
    const label=b.innerHTML
    b.textContent=t('explain.preparingClip')
    let src=item.video
    try {src ||= (await api('study',{lesson:id,kind:'explain',at:sec,topic:item.topic},{signal})).video}
    catch(err){b.innerHTML=label;throw err}
    if(signal.aborted || !b.isConnected)return
    if(!src){
      const note=document.createElement('p')
      note.className='helper'
      note.setAttribute('role','status')
      note.textContent=t('explain.noClip')
      b.replaceWith(note)
      return
    }
    item.video=src
    $('.explain-media',practicePanel).innerHTML=`<video class="explanation" src="${e(src)}" aria-label="${t('explain.videoLabel',{title:e(item.title)})}" controls playsinline autoplay muted></video>`
    const beats=$('.beats',practicePanel)
    beats.classList.add('timed')
    beats.innerHTML=item.steps.map((s,i)=>`<li><button data-step="${i}"><b>${t('explain.step.'+i)} · <time>${time(i*6)}</time></b><span>${e(s)}</span></button></li>`).join('')
    const explanation=$('.explanation',practicePanel), links=$$('[data-step]',beats)
    const highlight=()=>{
      const active=Math.min(links.length-1,Math.floor(explanation.currentTime/6))
      links.forEach((link,i)=>{
        if(i===active)link.setAttribute('aria-current','step')
        else link.removeAttribute('aria-current')
      })
    }
    explanation.ontimeupdate=highlight
    explanation.onseeked=highlight
    links.forEach((link,i)=>link.onclick=()=>{
      explanation.currentTime=i*6
      highlight()
      explanation.play().catch(()=>{})
    })
    highlight()
    b.remove()
    explanation.focus({preventScroll:true})
  }
  async function requestItem(kind,topic,cutoff,fresh=false) {
    if(practice==='loading')return
    const now=pausedAt()
    if(kind==='quiz' && returnToQuestion())return
    const sec=cutoff??now
    if(!finished(sec).length){toast(t('practice.finishFirst'));return}
    if(kind==='quiz' && practice==='quiz' && topic===undefined){
      reveal()
      $('.question',practicePanel).focus({preventScroll:true})
      return
    }
    const mark=++ticket
    // An unavailable extra must not replace useful feedback or a pending retry
    // with the question whose answer the learner has just seen.
    const previous=fresh && kind==='quiz' && practice==='result' ? [...practicePanel.childNodes] : null
    // An explanation opened from an answer goes back to that answer.
    if(kind==='explain' && practice!=='explanation')resume=practice==='result' ? [...practicePanel.childNodes] : null
    function restoreResult(unavailable) {
      practice='result'
      practicePanel.replaceChildren(...previous)
      const more=$('[data-another]',practicePanel)
      if(unavailable) {
        const note=document.createElement('p')
        note.className='helper'
        note.setAttribute('role','status')
        note.textContent=t('practice.noNewQuestion')
        more.replaceWith(note)
      }
      if(liveTab==='practice') (unavailable?$('.verdict',practicePanel):more).focus()
    }
    practice='loading'
    shown=null
    practicePanel.innerHTML=`<div class="thinking" role="status"><b>${t('practice.preparing.'+kind)}</b><p>${t(fresh?'practice.checkingUpTo':'practice.usingUpTo',{time:time(sec)})}</p>
      <button class="text-link" ${previous?'data-cancel-extra':'data-home'}>${t('common.cancel')}</button></div>
      <div class="bars" aria-hidden="true"><i></i><i></i><i></i><i></i></div>`
    if(previous)$('[data-cancel-extra]',practicePanel).onclick=()=>{
      ticket++
      restoreResult(false)
    }
    reveal()
    await save()
    if(signal.aborted || ticket!==mark)return
    try{
      // A prepared explanation comes without its clip. A new one is made once, so its clip comes with it.
      const result=await api('study',{lesson:id,kind,at:sec,topic,fresh,...(kind==='explain'&&!fresh?{video:false}:{})},{signal})
      if(signal.aborted || ticket!==mark)return
      if(fresh&&!result.live) {
        if(previous)return restoreResult(true)
        result.fallback=true
      }
      if(kind==='quiz')renderQuiz(result,sec)
      else showExplanation(result,sec)
    }catch(err){
      if(signal.aborted||ticket!==mark)return
      if(previous)return restoreResult(true)
      practice='error'
      if(err.code==='no_practice'){
        api('state',undefined,{signal}).then(sync).catch(()=>{})
        practicePanel.innerHTML=`<div class="empty" role="status"><h2>${e(err.message)}</h2><p class="helper">${t('lecture.noPractice')}</p></div>
          <div class="practice-menu"><button class="button soft" data-sections="${kind}">${t('lecture.otherSection')}</button>
            <button class="text-link" data-home>${t('practice.back')}</button></div>`
        return
      }
      practicePanel.innerHTML=`<p role="alert">${e(err.message)}</p><button class="text-link" data-home>${t('practice.back')}</button>`
    }
  }
  function next(dir) {
    const l=dir<0?course.lessons[index-1]:upcoming()
    if(l)location.hash='#watch/'+l.id
    else toast(t(dir<0?'player.firstLesson':'player.pathEnd'))
  }
  function credits() {
    video.pause()
    modal(`${modalTitle(t('credits.title'))}<p>${lesson.credit?e(lesson.credit):t('credits.original')}</p>
      ${id==='phases'?`<p class="credit">${t('credits.moon')} <a class="text-link" target="_blank" rel="noopener" href="https://svs.gsfc.nasa.gov/5587/">${t('credits.moonLink')} ${icon('arrowUp',16)}</a></p>`:''}
      <p class="credit">${t('credits.ai')}</p>`)
  }
  function replay(sec) {
    control.jump(sec)
    if(video.paused)control.toggle()
    if(narrow())stage.scrollIntoView({block:'nearest'})
  }
  root.addEventListener('click',ev=>{
    const b=ev.target.closest('button')
    if(!b||b.disabled)return
    const d=b.dataset
    if(d.tab)tab(d.tab)
    if('keys'in d){video.pause();shortcuts()}
    if('credits'in d)credits()
    if('jump'in d) {
      if('cue'in d)event('transcript',Number(d.jump))
      replay(Number(d.jump))
    }
    if('quiz'in d){
      if(lecture && !draft && practice!=='quiz')topics('quiz')
      else requestItem('quiz')
    }
    if('sections'in d)topics(d.sections)
    if('finish'in d)busy(b,async()=>{
      const snapshot=await api('review',{lesson:id,topic:Number(d.finish)})
      if(!signal.aborted){sync(snapshot);toast(t('player.reviewFinished'))}
    })
    if('another'in d)requestItem('quiz',Number(d.another),Number(d.at),true)
    if('prepared'in d)requestItem('quiz',Number(d.prepared),Number(d.at))
    if('topics'in d)topics()
    if('explain'in d)requestItem('explain',Number(d.explain),Number(d.at))
    if('home'in d){
      if(['loading','error'].includes(practice))leave()
      else if(!returnToQuestion()){ticket++;practice='';practiceHome()}
    }
    if(shown) {
      if('close'in d)leave()
      if('more'in d)requestItem('explain',shown.item.topic,shown.sec,true)
      if('source'in d)replay(shown.item.start)
      if('clip'in d)busy(b,()=>playClip(b))
    }
  },{signal})
  document.addEventListener('keydown',ev=>{
    if(ev.key==='Escape' && shown && !ev.defaultPrevented && !$('#dialog').open && !document.fullscreenElement)leave()
  },{signal})
  $('.tabs',root).addEventListener('keydown',ev=>{
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(ev.key))return
    ev.preventDefault()
    const names=['map','transcript','practice']
    const i=names.indexOf(liveTab)
    tab(names[ev.key==='Home'?0:ev.key==='End'?2:(i+(ev.key==='ArrowRight'?1:2))%3],true)
  },{signal})
  refresh()
  updateTime(0)
  control=bindControls({root,video,lesson,autoplay,signal,save,event,next,changeTime:updateTime,
    startAt:start ?? lesson.chapters[section]?.start,
    onPlay:()=>updateTime(video.currentTime),onPause:()=>updateTime(video.currentTime)})
  const captions=$('track',video)
  if(lecture && captions){
    if(captions.readyState===2)buildCues(captions.track)
    else captions.addEventListener('load',()=>buildCues(captions.track),{signal})
  }
  const timer=setInterval(()=>{if(!video.paused)save()},5000)
  window.addEventListener('pagehide',()=>{if(video.readyState) save()},{signal})
  document.addEventListener('visibilitychange',()=>{if(document.hidden)save()},{signal})
  return {
    // Where the film is now, or null before it has loaded.
    time() { return video.readyState ? Math.min(video.currentTime,lesson.duration) : null },
    searchPoint() {
      const sec=pausedAt()
      return finished(sec).length?{lesson:id,at:sec,saved:save()}:null
    },
    replayChapter(i,from) {
      const ch=lesson.chapters[i]
      if(!ch || signal.aborted)return
      control.jump(from ?? ch.start)
      if(video.paused)control.toggle()
      stage.scrollIntoView({block:'nearest'})
    },
    async dispose() {
      lifetime.abort()
      clearInterval(timer)
      video.pause()
      await save()
      video.removeAttribute('src')
      video.load()
    }
  }
}
