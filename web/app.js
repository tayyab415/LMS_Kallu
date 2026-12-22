import { openCharts, showRecord } from './charts/index.js'
import { $, $$, api, busy, dismiss, duration, escape as e, findLesson,
  icon, modal, modalTitle, owner, time, toast } from './shared.js'
import { courseView, interestChoices, library, navbar, profile, today } from './views.js'
import { mountPlayer } from './player.js'
import { openReview } from './review.js'
import { openSearch } from './discovery.js'

const main = $('#main')
let state, player, playSoon = false, turn = 0
const course = id => state.courses.find(c=>c.id===id)
const navigate = hash => { if (location.hash===hash) render(); else location.hash=hash }

async function render() {
  const current = ++turn
  dismiss()
  const autoplay = playSoon
  playSoon = false
  const previous = player
  player = null
  if (previous) await previous.dispose()
  if (!state || previous || ['','#today','#profile'].includes(location.hash)) {
    try {
      const snapshot = await api('state')
      if (current!==turn) return
      state = snapshot
    } catch {
      main.innerHTML = `<section class="page-lead"><h1>Can’t open your courses</h1>
        <p>Check your connection and try again. Your progress stays saved.</p><button class="button primary" data-retry>Try again</button></section>`
      return
    }
  }
  if (current!==turn) return
  let [page,id,section,start,end] = location.hash.slice(1).split('/')
  const titles = {today:'Dashboard',courses:'My courses',explore:'Explore',profile:'Your learning profile'}
  if (page==='course' && course(id)) titles.course=course(id).title
  if (page==='charts') {
    if(!course('data').enrolled) {location.replace('#course/data'); return}
    titles.charts='Chart practice'
  }
  if (page==='watch') {
    const c = owner(state,id)
    if (c?.enrolled) titles.watch=findLesson(state,id).title
    else if (c) { location.replace('#course/'+c.id); return }
  }
  if (!Object.hasOwn(titles,page)) page='today'
  document.title = titles[page]+' • Orbit'
  document.body.dataset.page = page
  $('#top').innerHTML = navbar(state,page)
  main.className = 'shell '+page
  switch (page) {
    case 'courses': case 'explore': main.innerHTML=library(state,page==='explore'); break
    case 'charts': {
      const container = document.createElement('div')
      main.replaceChildren(container)
      openCharts(container,id)
      break
    }
    case 'profile': {
      main.innerHTML=profile(state)
      if (course('data').enrolled) {
        const block=document.createElement('section')
        block.className='panel chart-block chart-profile'
        $('.profile-layout>div',main).append(block)
        showRecord(block).catch(()=>{block.textContent='Could not load your chart practice record.'})
      }
      break
    }
    case 'course': main.innerHTML=courseView(state,course(id)); break
    case 'watch':
      player=mountPlayer(main,state,id,autoplay,updated=>{state=updated},
        /^\d+$/.test(section)?Number(section):null, Number(start), Number(end))
      break
    default: main.innerHTML=today(state)
  }
  window.scrollTo(0,0)
  main.focus({preventScroll:true})
}

async function setPath(c,budget,answers={}) {
  const result = await api('path',{course:c.id,budget,answers})
  state=result.state
  return result.results
}

function usePlan(c) {
  let budget = c.budget
  const choices=[30,60,null]
  const dlg=modal(`${modalTitle('How much time do you have?')}
    <p class="dialog-intro">${e(c.title)} takes ${duration(c.duration)}. We’ll suggest whole lessons that fit. You can always open the rest.</p>
    <div class="time-options">${choices.map(s=>`<button class="choice" aria-pressed="${budget===s}" data-time="${s??''}">
      ${icon(s?'timer':'layers',24)}<span>${s===null?'No limit':duration(s)}</span></button>`).join('')}</div>
    <div class="hint">${icon('quiz',22)}<div><b>Already know some of this?</b>
      <p>Try three quick questions to leave familiar topics out of your path.</p></div></div>
    <div class="form-actions"><button class="button primary wide" data-entry>Try the quick check ${icon('arrow',17)}</button>
      <button class="button plain wide" data-skip>Skip the check</button></div>`)
  $$('[data-time]',dlg).forEach(b=>b.onclick=()=>{
    budget=b.dataset.time?Number(b.dataset.time):null
    $$('[data-time]',dlg).forEach(node=>node.setAttribute('aria-pressed',String(b===node)))
  })
  const skip=$('[data-skip]',dlg)
  skip.onclick=()=>busy(skip,async()=>{
    await setPath(c,budget)
    dismiss()
    navigate('#course/'+c.id)
    toast('Your path is ready.')
  })
  const start=$('[data-entry]',dlg)
  start.onclick=()=>busy(start,async()=>{
    const questions=await api('entry/'+c.id)
    if (start.isConnected && dlg.open) diagnose(c,budget,questions,0,{})
  })
}

function diagnose(c,budget,qs,i,answers) {
  const q=qs[i]
  const last=i===qs.length-1
  const dlg=modal(`${modalTitle('Quick check')}
    <div class="step-row"><span>Question ${i+1} of ${qs.length}</span><span>${budget?duration(budget):'No time limit'}</span></div>
    <div class="track"><i style="width:${100*(i+1)/qs.length}%"></i></div>
    <h3 class="question">${e(q.question)}</h3>
    <div class="option-list">${q.choices.map((choice,n)=>`<button class="option" aria-pressed="${answers[q.id]===n}" data-choice="${n}">
      <i>${String.fromCharCode(65+n)}</i>${e(choice)}</button>`).join('')}</div>
    <div class="row-between quiz-actions"><button class="button plain" data-pass>Skip question</button>
      <button class="button primary" data-advance ${answers[q.id]===undefined?'disabled':''}>${last?'Build my path':'Next'} ${icon('arrow',16)}</button></div>
      ${i?'<button class="text-link" data-prev>Previous question</button>':''}`)
  const next=$('[data-advance]',dlg)
  $$('[data-choice]',dlg).forEach(b=>b.onclick=()=>{
    answers[q.id]=Number(b.dataset.choice)
    $$('[data-choice]',dlg).forEach(node=>node.setAttribute('aria-pressed',String(b===node)))
    next.disabled=false
  })
  if (i) $('[data-prev]',dlg).onclick=()=>diagnose(c,budget,qs,i-1,answers)
  const advance=async()=>{
    if (!last) return diagnose(c,budget,qs,i+1,answers)
    const results=await setPath(c,budget,answers)
    if (!dlg.open || !next.isConnected) return
    const path=course(c.id).path
    const d=modal(`${modalTitle('Your path is ready')}
      <p class="dialog-intro">${path.length?`We suggest ${path.length===1?'one lesson':path.length+' lessons'} for this session. Every lesson stays available.`:
         course(c.id).fullPath.length?'No remaining lesson fits this session. You can extend it on the course page.':'You’ve covered the topics in this course. Revisit any lesson you like.'}</p>
      <div class="results">${results.map(r=>`<div><i class="tone ${r.correct?'green':'gold'}">${icon(r.correct?'check':'replay',17)}</i>
        <div><b>${r.correct?'Correct':'Review'} · ${e(findLesson(state,r.lesson).title)}</b><p>${e(r.explanation)}</p>${r.counts?'':'<small>You tried this before. Your earlier result stays on your profile.</small>'}</div></div>`).join('')}</div>
      <button class="button primary wide" data-done>View course map ${icon('arrow',17)}</button>`,'',()=>{
        if(location.hash==='#course/'+c.id) render()
      })
    $('[data-done]',d).onclick=()=>{dismiss();if(location.hash!=='#course/'+c.id)navigate('#course/'+c.id)}
  }
  next.onclick=()=>busy(next,advance)
  const pass=$('[data-pass]',dlg)
  pass.onclick=()=>busy(pass,async()=>{delete answers[q.id];await advance()})
}

function interests() {
  const dlg=modal(`${modalTitle('What interests you?')}
    <p class="dialog-intro">Pick any subjects you like. We’ll save them to your profile and suggest a course to start with.</p>
    ${interestChoices(state)}
    <div class="form-actions"><button class="button primary wide" data-save-interests>Save interests</button>
    <button class="button plain wide" data-close>Cancel</button></div>`,'interests-dialog')
  const save=$('[data-save-interests]',dlg)
  save.onclick=()=>busy(save,async()=>{
    const selected=$$('input:checked',dlg).map(input=>input.value)
    const updated=await api('profile',{interests:selected})
    if(!dlg.open || !save.isConnected)return
    state=updated
    dismiss()
    await render()
    $('.starter .light',main)?.focus({preventScroll:true})
    toast(selected.length?'Suggestions updated.':'Interests cleared.')
  })
}

function search(here=false) {
  const place=player?.searchPoint()
  openSearch(state,(lesson,topic,snapshot)=>{
    dismiss()
    if(place?.lesson===lesson && player && !snapshot) {
      player.replayChapter(Number(topic))
      return
    }
    if(snapshot)state=snapshot
    playSoon=true
    navigate('#watch/'+lesson+'/'+topic)
  },'',place,here)
}

// Update the current page in place. An unsaved name or interest stays in the form.
function redraw(next, focus) {
  const page=document.body.dataset.page
  state=next
  if(!['today','explore','profile'].includes(page))return
  const pos=scrollY
  const prefs=$('#preferences')
  const expanded=$$('.profile-layout details').map(panel=>panel.open)
  main.innerHTML=page==='today'?today(state):page==='explore'?library(state,true):profile(state)
  if(prefs) {
    $('#preferences').replaceWith(prefs)
    $$('.profile-layout details').forEach((panel,i)=>{if(i<expanded.length)panel.open=expanded[i]})
  }
  window.scrollTo(0,pos)
  if(focus && !$('#dialog').open)($(focus) || main).focus({preventScroll:true})
}

async function setHidden(id,hidden) {
  const target=course(id)
  const current=turn
  const next=await api('suggestion',{course:id,hidden})
  if(turn!==current)return
  redraw(next,hidden?'[data-hide],.manage-hidden':'[data-restore],[data-hide]')
  if(hidden)toast('Hidden from suggestions.',()=>setHidden(id,false))
  else toast(target.title+' can appear in suggestions again.')
}

async function afterReview(next,message) {
  const current=turn
  try {
    const snapshot=next || await api('state')
    if(current!==turn)return
    redraw(snapshot,'[data-later],.answer-summary summary')
    if(message)toast(message)
    if(!next)toast('Your review list changed. Here’s what’s ready now.')
  } catch(err){toast(err.message)}
}

document.addEventListener('submit', ev=>{
  if (ev.target.id!=='preferences') return
  ev.preventDefault()
  const fields=new FormData(ev.target)
  busy($('[type="submit"]',ev.target),async()=>{
    state=await api('profile',{name:fields.get('name'),interests:fields.getAll('topics'),signals:fields.has('signals')})
    await render()
    toast('Your profile is saved.')
  })
})
document.addEventListener('click', ev=>{
  const b=ev.target.closest('a,button')
  if(!b) return
  if (b.classList.contains('skip')) {ev.preventDefault();main.focus();return}
  const d=b.dataset
  if('play' in d && !ev.ctrlKey && !ev.metaKey) playSoon=true
  if('retry' in d) render()
  if('search' in d) search()
  if('findHere' in d) search(true)
  if('later' in d){
    const started=turn
    busy(b,()=>openReview(b,(...args)=>{if(started===turn)return afterReview(...args)}))
  }
  if('hide' in d)busy(b,()=>setHidden(d.hide,true))
  if('restore' in d)busy(b,()=>setHidden(d.restore,false))
  if('interests' in d) interests()
  if('plan' in d) usePlan(course(d.plan))
  if('joinCharts' in d) busy(b,async()=>{
    await setPath(course('data'),null)
    navigate('#charts')
  })
  if('enrol' in d || 'start' in d) busy(b,async()=>{
    const c=d.start?owner(state,d.start):course(d.enrol)
    await setPath(c,null)
    const lid=d.start || course(c.id).path[0] || c.lessons[0].id
    playSoon=true
    navigate('#watch/'+lid)
  })
  if('reset' in d) {
    const dlg=modal(`${modalTitle('Start fresh?')}
      <p class="dialog-intro">This clears your name, courses, watch history, answers and interests on this device. We’ll keep your activity setting. You can’t undo this.</p>
      <div class="row-between"><button class="button soft" data-close>Keep my progress</button>
      <button class="button danger-fill" data-confirm>Clear and start</button></div>`)
    const confirm=$('[data-confirm]',dlg)
    confirm.onclick=()=>busy(confirm,async()=>{
      state=await api('reset',{confirm:true})
      dismiss()
      navigate('#today')
    })
  }
})
document.addEventListener('keydown',ev=>{
  if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k' && !$('#dialog').open) {
    ev.preventDefault()
    if(!document.fullscreenElement)search()
  }
})
window.addEventListener('hashchange',render)
render()
