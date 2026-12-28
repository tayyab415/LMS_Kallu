import { $, $$, api, busy, dismiss, escape as e, findLesson, icon, lessonStatus,
  modal, modalTitle, owner, span, time, toast } from './shared.js'
import { bindControls, shortcuts, stageHTML } from './controls.js'
import { LectureVideo, watchUrl } from './youtube.js'

function layout(course,lesson) {
  return `<div class="watch-top">
    <a class="back" href="#course/${course.id}">${icon('back',17)}${e(course.title)}</a>
    <button class="keys" data-keys>${icon('keyboard',19)}Keyboard shortcuts</button></div>
    <div class="studio">
    <article class="screen">${stageHTML(lesson)}
      <div class="pause-tools">
        <span class="pause-note"></span><div class="pause-options">
          <button class="button soft" data-quiz>${icon('quiz',18)}Test yourself</button>
          <button class="button soft" data-topics>${icon('bulb',18)}Explain a topic</button>
        </div>
      </div>
      <div class="lesson-foot"><p>Lesson ${course.lessons.indexOf(lesson)+1} of ${course.lessons.length}</p>
      <h1>${e(lesson.title)}</h1>
      ${lesson.source?`<p class="lecture-credit">Lecture by <b>${e(lesson.source.channel)}</b> <span>·</span>
        <a class="text-link" target="_blank" rel="noopener" href="${watchUrl(lesson.source.video)}">Watch the original on YouTube ${icon('arrowUp',14)}</a></p>`:''}
      <div class="foot-meta"><span class="watch-stats"></span>
      <button class="text-link" data-credits>Lesson credits</button></div>
      <p role="alert" class="save-error" hidden></p>
      <div class="pending-review"></div></div>
    </article>
    <aside class="side panel" aria-label="Lesson tools">
      <div class="tabs" role="tablist" aria-label="Tools">
        ${[['map','Course map'],['transcript',lesson.source?'Sections':'Transcript'],['practice','Practice']].map(([tab,label])=>
          `<button role="tab" id="tab-${tab}" aria-selected="${tab==='map'}" tabindex="${tab==='map'?0:-1}"
            aria-controls="pane-${tab}" data-tab="${tab}">${label}</button>`).join('')}
      </div>
      <section class="tab-panel" role="tabpanel" id="pane-map" aria-labelledby="tab-map"></section>
      <section class="tab-panel" role="tabpanel" id="pane-transcript" aria-labelledby="tab-transcript" hidden>
        <div class="row-between"><h2>${lesson.source?'Sections in this course':'Transcript'}</h2>
          <button class="text-link" data-find-here hidden>${icon('search',16)} Search so far</button></div>
        <p class="helper section-help">Choose a section to jump to it.</p>
        <ol class="transcript-lines">
          ${lesson.source?'':lesson.chapters.map((ch,i)=>`<li><button data-jump="${ch.start}" data-cue="${i}">
            <time>${time(ch.start)}</time><b>${e(ch.title)}</b><span>${e(ch.text)}</span></button></li>`).join('')}</ol>
      </section>
      <section class="tab-panel" role="tabpanel" id="pane-practice" aria-labelledby="tab-practice" hidden></section>
    </aside></div>`
}

function mapBody(course,id) {
  const mins=course.remaining
  return `<h2>${e(course.title)}</h2>
    <div class="map-caption"><span>${course.lessons.filter(l=>l.watched).length} of ${course.lessons.length} lessons watched</span>
    <b>${course.viewed}%</b></div><div class="track"><i style="width:${course.viewed}%"></i></div>
    <ol class="chapter-list">
      ${course.lessons.map((l,i)=>{
        const current=l.id===id
        const done=l.watched && l.result!==false
        const label=lessonStatus(l)
        return `<li class="${current?'current':''} ${done?'complete':''}">
          <a href="#watch/${l.id}" ${current?'aria-current="step"':''}>
          <i class="number ${done?'done':l.result===false?'revisit':''}">${done?icon('check',18):current?icon('play',15):l.result===false?icon('replay',17):i+1}</i>
          <span>${e(l.title)}<small>${time(l.duration)} ${current?'· Now playing':label==='New'?'':'· '+label}</small></span>
          </a></li>`
      }).join('')}
    </ol>
    <a href="#course/${course.id}" class="map-footer">${icon('map',18)} ${mins===null?'Plan my time':time(mins)+' left in this session'} ${icon('chevron',17)}</a>`
}

export function mountPlayer(root,state,id,autoplay,updateState,section=null) {
  const lifetime = new AbortController()
  const {signal}=lifetime
  const lesson=findLesson(state,id)
  const course=owner(state,id)
  const index=course.lessons.indexOf(lesson)
  let control, pending=[], sending=Promise.resolve(), liveTab='map', saveBlocked=false, reviewKey=''
  let practice='', ticket=0, at=0, lastRank='', drawKey='', lastStatus='', draft=null
  // A lecture plays from YouTube. If the embed cannot load, the section list takes over.
  const lecture=lesson.source
  const length=span(lesson)
  let unavailable=false, listKey=''
  root.innerHTML=layout(course,lesson)
  const video=lecture?new LectureVideo($('#film',root),{video:lecture.video,length,title:lesson.title}):$('#film',root)
  const practicePanel=$('#pane-practice',root)
  const stage=$('#stage',root)
  const map=$('#pane-map',root)
  const button=$('.peek-button',root)
  const details=$('#peek-details',root)

  // A film opens a chapter once the pause is past its end. A lecture section must also
  // have been played, or marked by the learner when the embed could not play.
  const finished=t=>lesson.chapters.filter((ch,i)=>ch.end<=t && (!lecture || lesson.done[i]))
  const reachedEnd=()=>Math.max(0,...lesson.chapters.filter((ch,i)=>lesson.done[i]).map(ch=>ch.end))
  function sectionList() {
    if(!lecture)return
    const key=[unavailable,...lesson.done].join()
    if(key===listKey)return
    listKey=key
    $('.section-help',root).textContent=unavailable?
      'The lecture can’t play here. Watch a section on YouTube, then come back to practise.':
      'These parts of the lecture are used in this course. Choose one to jump to it.'
    $('.transcript-lines',root).innerHTML=lesson.chapters.map((ch,i)=>{
      const done=lesson.done[i]
      const note=`<time>${time(ch.start)} – ${time(ch.end)}</time>
        <b>${e(ch.title)}${done?`<i class="done-mark">${icon('check',13)}Finished</i>`:''}</b><span>${e(ch.text)}</span>`
      return unavailable?`<li class="offline-section"><div class="section-note">${note}</div>
        <div class="section-tools"><a class="text-link" target="_blank" rel="noopener" href="${watchUrl(lecture.video,ch.start)}">Watch on YouTube at ${time(ch.start)} ${icon('arrowUp',14)}</a>
        ${done?`<button class="text-link" data-prepared="${i}" data-at="${ch.end}">${icon('quiz',15)}Test yourself</button>`:
          `<button class="text-link" data-mark="${i}">I’ve watched this section</button>`}</div></li>`:
        `<li><button data-jump="${ch.start}" data-cue="${i}">${note}</button></li>`
    }).join('')
  }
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
      $('.ctrl-next',stage).title=after?'Next lesson · '+after.title+' (Shift+N)':'End of this path'
      button.innerHTML=`${icon('layers',15)}Course · ${course.viewed}% ${icon('down',13)}`
      details.innerHTML=`<strong>${e(course.title)}</strong><div class="track"><i style="width:${course.viewed}%"></i></div>
        ${after?`<a href="#watch/${after.id}"><small>Up next · ${time(after.duration)}</small>${e(after.title)} ${icon('chevron',15)}</a>`:
        `<a href="#course/${course.id}">See your course map ${icon('chevron',15)}</a>`}`
    }
    const meta=lecture?`${Math.floor(100*lesson.seconds/lesson.duration)}% of this course’s sections watched · ${time(lesson.duration)} of a ${time(length)} lecture`:
      `${Math.floor(100*lesson.seconds/lesson.duration)}% of lesson watched · ${time(lesson.duration)}`
    if(meta!==lastStatus){$('.watch-stats',root).textContent=meta;lastStatus=meta}
    const reviews=lesson.checks.filter(c=>!c.correct)
    const reviewState=JSON.stringify([lesson.watched,reviews])
    if(reviewKey!==reviewState) {
      reviewKey=reviewState
      $('.pending-review',root).innerHTML=reviews.map(c=>{
        const ch=lesson.chapters[c.topic]
        return `<div class="review-hint"><b>Revisit · ${e(ch.title)}</b>
          <p>${!c.canFinish?'Watch this section, then choose Test yourself to try a different question.':
            lesson.watched?'You tried both examples. Finish this review to move on without a pass or a later question.':
            'You tried both examples. Finish watching to close this review without a pass.'}</p>
          <div class="review-tools"><button class="text-link" data-jump="${ch.start}">${icon('replay',16)}Replay from ${time(ch.start)}</button>
          ${c.canFinish && lesson.watched?`<button class="text-link" data-finish="${c.topic}">Finish review</button>`:''}</div></div>`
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
    return {lesson:id,position:Math.min(video.currentTime || 0,length),ranges,events:pending.splice(0)}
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
      if(changed.done)lesson.done=changed.done
      if(signal.aborted)return
      refresh()
      if(lecture)updateTime(at)   // a section may have just been finished
    }).catch(err=>{
      if(signal.aborted)return
      if(err.status>=400 && err.status<500 && err.status!==429){
        saveBlocked=true
        const error=$('.save-error',root)
        error.textContent=err.message
        error.hidden=false
      }else toast('Progress hasn’t saved yet. Keep this tab open to retry.')
    })
    return sending
  }
  function updateTime(t) {
    at=unavailable?reachedEnd():t
    const count=finished(at).length
    const key=[count,video.paused,video.ended,video.paused?Math.floor(t):'',unavailable,lesson.done].join()
    if (drawKey===key)return
    drawKey=key
    sectionList()
    const paused=video.paused
    const enabled=count>0
    // Lecture sections are not in the search index, so the in-lesson search stays closed.
    $('[data-find-here]',root).hidden=!enabled || Boolean(lecture)
    $('.pause-note',root).textContent=unavailable?(enabled?'Practise on the sections you’ve finished':'Watch a section on YouTube to practise'):
      !enabled?(lecture?'Practice opens when you finish a section':`Practice opens at ${time(lesson.chapters[0].end)}`):
      !paused?'Pause to practise':video.ended?'Lesson finished':`Paused at ${time(at)}`
    $('.pause-tools',root).classList.toggle('playing',!paused)
    for(const b of $$('.pause-options button',root))b.disabled=!enabled
    // In a lecture the current section is the one playing, or the next one coming.
    const upto=lecture?lesson.chapters.findIndex(ch=>t<ch.end):count
    const current=upto<0?lesson.chapters.length-1:Math.min(upto,lesson.chapters.length-1)
    $$('.transcript-lines [data-cue]',root).forEach((b,i)=>b.setAttribute('aria-current',String(i===current)))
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
    if(name==='transcript')event('transcript',Math.min(at,length-.01))
    if(name==='practice'&&!practice)practiceHome()
  }
  function reveal() {
    tab('practice')
    if(matchMedia('(max-width: 980px)').matches || root.classList.contains('theatre')){
      $('.side',root).scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'nearest'})
    }
  }
  function practiceHome() {
    const enabled=finished(at).length>0
    const existing=$('.practice-menu [data-quiz]',practicePanel)
    if(existing && existing.disabled===!enabled)return
    practicePanel.innerHTML=`<h2>Practise as you go</h2>
      <p class="helper">${enabled?'Try a question or take a closer look at a topic you’ve reached. You can use the video while you answer.':
      unavailable?'Open the Sections tab, watch a section on YouTube and mark it as watched. Its questions open here.':
      lecture?'Watch a section to its end. Then pause to try a question or get an explanation.':
      'Watch to '+time(lesson.chapters[0].end)+' to finish the first topic. Then pause to try a question or get an explanation.'}</p>
      <div class="practice-menu"><button class="button soft" data-quiz ${enabled?'':'disabled'}>${icon('quiz',18)}Test yourself</button>
        <button class="button soft" data-topics ${enabled?'':'disabled'}>${icon('bulb',18)}Explain a topic</button></div>`
  }
  function pausedAt() {
    video.pause()
    return unavailable?reachedEnd():Math.min(video.currentTime,length)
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
  function topics() {
    const t=pausedAt()
    const list=finished(t)
    if(!list.length)return
    if($('[data-submit][aria-busy=true]',practicePanel))return
    // Detach the live controls. Their selection, submit handler and original
    // pause limit must survive an explanation or a cancelled request.
    if(practice==='quiz')draft=[...practicePanel.childNodes]
    ticket++
    practice='topics'
    practicePanel.innerHTML=`<h2>Which topic?</h2>
      <p class="helper">Choose a section you’ve reached by ${time(t)}.</p>
      <div class="practice-menu">${list.map(ch=>`<button class="topic" data-explain="${lesson.chapters.indexOf(ch)}" data-at="${t}"><span>
        <small>${time(ch.start)} – ${time(ch.end)}</small>${e(ch.title)}</span>${icon('chevron',17)}</button>`).join('')}</div>
      <button class="text-link" data-quiz>${draft?'Back to question':'Test yourself instead'} ${icon('arrow',16)}</button>`
    reveal()
    $('.topic',practicePanel)?.focus({preventScroll:true})
  }
  function renderQuiz(item,t) {
    practice='quiz'
    practicePanel.innerHTML=`<div class="question-intro"><span>${item.live?'Extra practice':item.followUp?'Follow-up check':'Open-book check'}</span><small>Up to ${time(t)}</small></div>
      <h2 class="question" tabindex="-1">${e(item.question)}</h2>
      <div class="option-list">${item.choices.map((answer,i)=>`<button class="option" aria-pressed="false" data-option="${i}">
        <i>${String.fromCharCode(65+i)}</i>${e(answer)}</button>`).join('')}</div>
      <div class="feedback" aria-live="polite"></div><button class="button primary wide" data-submit disabled>Check answer</button>
      <div class="quiz-footer">${item.live?'AI practice can contain mistakes. Check the lesson if you’re unsure. Your course map stays the same.':item.counts?'Use the video while you answer.':'Practice only · Your earlier result stays on your profile.'}</div>
      ${item.live?`<button class="text-link alternate" data-prepared="${item.topic}" data-at="${t}">Return to the course question</button>`:''}`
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
      choices[result.answer].classList.add('correct')
      choices[result.answer].querySelector('i').innerHTML=icon('check',17)
      if(!result.correct)choices[choice].classList.add('wrong')
      submit.remove()
      if(result.counts)$('.quiz-footer',practicePanel).remove()
      else if(item.counts)$('.quiz-footer',practicePanel).textContent='Already checked. Your earlier result stays on your profile.'
      $('.feedback',practicePanel).innerHTML=`<div class="result ${result.correct?'pass':''}">
        <h3 tabindex="-1">${result.correct?'That’s right':'Review this idea'}</h3>
        ${result.choiceFeedback?`<p class="chosen-note">${e(result.choiceFeedback)}</p>`:''}
        ${result.correct?'':`<p><b>Why ${String.fromCharCode(65+result.answer)} works</b></p>`}
        <p>${e(result.explanation)}</p>
        <button class="text-link" data-jump="${result.evidence?.start??item.start}">${icon('replay',16)} Replay from ${time(result.evidence?.start??item.start)}</button>
        <details><summary>${lecture?'From the section notes':'Lesson evidence'}</summary><p>“${e(result.quote)}”</p></details>
      </div>
      <div class="practice-menu">
        ${result.counts&&!result.correct&&result.canRetry?`<button class="button primary" data-prepared="${item.topic}" data-at="${t}">Try a different question</button>`:''}
        <button class="button soft" data-explain="${item.topic}" data-at="${t}">${icon('bulb',18)}Explain this idea</button>
        ${item.canCreate?`<button class="button soft" data-another="${item.topic}" data-at="${t}">${icon('quiz',18)}New AI question</button>`:''}
        <button class="button plain" data-home>Back to practice</button></div>`
      $('.feedback h3',practicePanel).focus()
    })
    $('.question',practicePanel).focus({preventScroll:true})
  }
  function showExplanation(item,t) {
    pausedAt()
    let another=false
    const dlg=modal(`${modalTitle(item.title)}
      ${item.fallback?'<p class="helper" role="status">A new example isn’t available. You can still use this guided replay.</p>':''}
      ${item.video?`<video class="explanation" src="${e(item.video)}" aria-label="Silent, captioned explanation of ${e(item.title)}" controls playsinline autoplay muted></video>`:
        lecture?'<p class="helper">Read the three steps. Then replay the section to see it worked out.</p>':
        '<p class="helper">The clip couldn’t be created. You can still read each step below.</p>'}
      <ol class="beats${item.video?' timed':''}">${item.steps.map((s,i)=>item.video?
         `<li><button data-step="${i}"><time>${time(i*6)}</time><span>${e(s)}</span></button></li>`:
         `<li>${e(s)}</li>`).join('')}</ol>
      <details class="source-note"><summary>${item.live?'New AI example':lecture?'Worked steps':'Guided replay'} · ${lecture?'Section notes for':'Lesson evidence at'} ${time(item.start)}</summary>
        <p>“${e(item.quote)}”</p></details>
      ${item.live?'<p class="quiz-footer">AI examples can contain mistakes. Replay the source to check this one.</p>':''}
      <div class="example-tools">
        ${item.canCreate?`<button class="text-link alternate" data-more>New AI example</button>`:''}
        <button class="text-link" data-source>Replay source</button>
        <button class="button primary" data-close>${draft?'Back to question':'Back to lesson'}</button>
      </div>`,
      'explanation-dialog',()=>{
        $('.explanation',dlg)?.pause()
        if(signal.aborted)return
        if(another)requestItem('explain',item.topic,t,true)
        else returnToQuestion()
      })
    const explanation=$('.explanation',dlg)
    if(explanation){
      const links=$$('[data-step]',dlg)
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
    }
    const more=$('[data-more]',dlg)
    if(more)more.onclick=()=>{another=true;dismiss()}
    $('[data-source]',dlg).onclick=()=>{dismiss();replay(item.start)}
  }
  async function requestItem(kind,topic,cutoff,fresh=false) {
    if(practice==='loading')return
    const now=pausedAt()
    if(kind==='quiz' && returnToQuestion())return
    const t=cutoff??now
    if(!finished(t).length){toast(lecture?'Finish a section to practise.':'Finish the first topic to practise.');return}
    if(kind==='quiz' && practice==='quiz' && topic===undefined){
      reveal()
      $('.question',practicePanel).focus({preventScroll:true})
      return
    }
    const mark=++ticket
    const pos=kind==='quiz'?'question':'explanation'
    // An unavailable extra must not replace useful feedback or a pending retry
    // with the question whose answer the learner has just seen.
    const previous=fresh && kind==='quiz' && practice==='result' ? [...practicePanel.childNodes] : null
    function restoreResult(unavailable) {
      practice='result'
      practicePanel.replaceChildren(...previous)
      const more=$('[data-another]',practicePanel)
      if(unavailable) {
        const note=document.createElement('p')
        note.className='helper'
        note.setAttribute('role','status')
        note.textContent='A new question isn’t available. Your answer and feedback are still here.'
        more.replaceWith(note)
      }
      if(liveTab==='practice') (unavailable?$('.feedback h3',practicePanel):more).focus()
    }
    practice='loading'
    practicePanel.innerHTML=`<div class="thinking" role="status"><i></i><b>Preparing your ${pos}…</b><p>${fresh?'Checking a new example against':'Using'} the lesson up to ${time(t)}.</p>
      <button class="text-link" ${previous?'data-cancel-extra':'data-home'}>Cancel</button></div>`
    if(previous)$('[data-cancel-extra]',practicePanel).onclick=()=>{
      ticket++
      restoreResult(false)
    }
    reveal()
    await save()
    if(signal.aborted || ticket!==mark)return
    try{
      const result=await api('study',{lesson:id,kind,at:t,topic,fresh},{signal})
      if(signal.aborted || ticket!==mark)return
      if(fresh&&!result.live) {
        if(previous)return restoreResult(true)
        result.fallback=true
      }
      if(kind==='quiz')renderQuiz(result,t)
      else{
        practice='explanation'
        practicePanel.innerHTML=`<h2>${e(result.title)}</h2><p class="helper">From ${time(result.start)} · ${e(result.steps[0])}</p>
          <div class="practice-menu">
          <button class="button primary" data-show>${icon('play',17)}View explanation</button>
          <button class="button soft" data-topics>Choose another topic</button>
          <button class="button plain" data-home>${draft?'Back to question':'Back to practice'}</button></div>`
        $('[data-show]',practicePanel).onclick=()=>showExplanation(result,t)
        if(liveTab==='practice' && video.paused && !$('#dialog').open)showExplanation(result,t)
      }
    }catch(err){
      if(signal.aborted||ticket!==mark)return
      if(previous)return restoreResult(true)
      practice='error'
      practicePanel.innerHTML=`<p role="alert">${e(err.message)}</p><button class="text-link" data-home>Back to practice</button>`
    }
  }
  function next(dir) {
    const l=dir<0?course.lessons[index-1]:upcoming()
    if(l)location.hash='#watch/'+l.id
    else toast(dir<0?'This is the first lesson.':'You’re at the end of this path.')
  }
  // With no working embed, a replay opens the same moment on YouTube.
  function replay(t) {
    if(unavailable){window.open(watchUrl(lecture.video,t),'_blank','noopener');return}
    control.jump(t)
    if(video.paused)control.toggle()
  }
  function credits() {
    video.pause()
    if(lecture) {
      modal(`${modalTitle('Lesson credits')}
        <p>This lesson plays “${e(lecture.title)}” by <b>${e(lecture.channel)}</b>, from YouTube. The lecture belongs to its creator.
        Language: ${e(lecture.language)}.</p>
        <p class="credit"><a class="text-link" target="_blank" rel="noopener" href="${watchUrl(lecture.video)}">Watch the original on YouTube ${icon('arrowUp',16)}</a>
        ${course.credit?.playlist?` <span>·</span> <a class="text-link" target="_blank" rel="noopener" href="${e(course.credit.playlist)}">See the full series ${icon('arrowUp',16)}</a>`:''}</p>
        <p class="credit">Orbit wrote the section notes, questions and explanations. They cover the listed sections only. Check an answer against the lecture if something looks off.</p>`)
      return
    }
    modal(`${modalTitle('Lesson credits')}<p>Original lesson and diagrams for Orbit, with an AI-generated voice.</p>
      ${id==='phases'?`<p class="credit">Moon imagery from NASA’s Scientific Visualization Studio. <a class="text-link" target="_blank" rel="noopener" href="https://svs.gsfc.nasa.gov/5587/">View the original sequence ${icon('arrowUp',16)}</a></p>`:''}
      <p class="credit">Practice questions and short explanations use AI. Check an answer against the lesson if something looks off.</p>`)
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
      if(!unavailable && matchMedia('(max-width: 980px)').matches)stage.scrollIntoView({block:'nearest'})
    }
    if('mark'in d)busy(b,async()=>{
      const marked=await api('section',{lesson:id,topic:Number(d.mark)})
      if(signal.aborted)return
      lesson.done=marked.done
      updateTime(at)
      if(!practice)practiceHome()
    })
    if('quiz'in d)requestItem('quiz')
    if('finish'in d)busy(b,async()=>{
      const snapshot=await api('review',{lesson:id,topic:Number(d.finish)})
      if(!signal.aborted){sync(snapshot);toast('Review finished. Your passed checks haven’t changed.')}
    })
    if('another'in d)requestItem('quiz',Number(d.another),Number(d.at),true)
    if('prepared'in d)requestItem('quiz',Number(d.prepared),Number(d.at))
    if('topics'in d)topics()
    if('explain'in d)requestItem('explain',Number(d.explain),Number(d.at))
    if('home'in d&&!returnToQuestion()){ticket++;practice='';practiceHome()}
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
  if(lecture) {
    const available=on=>()=>{
      if(signal.aborted)return
      unavailable=!on
      drawKey=''
      updateTime(on?video.currentTime:0)
      if(!on){ticket++;practice='';practiceHome();tab('transcript')}
    }
    video.addEventListener('error',available(false),{signal})
    video.addEventListener('loadedmetadata',available(true),{signal})
  }
  control=bindControls({root,video,lesson,autoplay,signal,save,event,next,changeTime:updateTime,
    // A first visit to a lecture starts at the first section used in the course.
    startAt:lesson.chapters[section]?.start ?? (lecture && !lesson.position && !lesson.seconds?lesson.chapters[0].start:undefined),
    onPlay:()=>updateTime(video.currentTime),onPause:()=>updateTime(video.currentTime)})
  const timer=setInterval(()=>{if(!video.paused)save()},5000)
  window.addEventListener('pagehide',()=>{if(video.readyState) save()},{signal})
  document.addEventListener('visibilitychange',()=>{if(document.hidden)save()},{signal})
  return {
    searchPoint() {
      const t=pausedAt()
      return !lecture && finished(t).length?{lesson:id,at:t,saved:save()}:null
    },
    replayChapter(i) {
      const ch=lesson.chapters[i]
      if(!ch || signal.aborted)return
      replay(ch.start)
      if(!unavailable)stage.scrollIntoView({block:'nearest'})
    },
    async dispose() {
      lifetime.abort()
      clearInterval(timer)
      video.pause()
      await save()
      if(lecture){video.destroy();return}
      video.removeAttribute('src')
      video.load()
    }
  }
}
