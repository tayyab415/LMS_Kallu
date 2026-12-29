import { $, $$, api, busy, chip, dismiss, duration, escape as e, findLesson,
  icon, modal, modalTitle, option, owner, showing, toast } from './shared.js'
import { courseView, interestChoices, joinDialog, library, navbar, profile, today } from './views.js'
import { mountPlayer } from './player.js'
import { mountArchiveItem, mountArchiveList } from './archive.js'
import { openReview } from './review.js'
import { openSearch } from './discovery.js'
import { setLang, t, tn } from './i18n.js'

const main = $('#main')
let state, player, playSoon = false, startAt = null, turn = 0
// A restore of the sample students that has been confirmed and not yet answered. Its answer
// decides what there is to draw, so a move to another page waits for it.
let restoring = null
// A restore whose answer was lost, as {before}: the record that was to be replaced. It may have
// happened, or may still happen. It stays here until what is saved has been read and, if the
// record is still that one, marked. Until then nothing is drawn or played.
let unsettled = null, settling = null
// A read of what is saved failed. What the page holds may be old, so the next draw reads again.
let dirty = false
const within = ms => ({signal:AbortSignal.timeout(ms)})
// Only a whole reply counts as what is saved.
const whole = found => {
  if (typeof found.shown!=='string' || !Array.isArray(found.personas) || !Array.isArray(found.courses)) throw new Error(t('error.save'))
  return found
}
// With a time limit: if Orbit cannot be reached, the page says so and offers to try again.
const read = async () => whole(await api('state',undefined,within(8000)))
// Settles a restore whose answer was lost. One at a time: every redraw that comes meanwhile
// waits for the same one. It reads which record is current. If that is still the one that was
// to be replaced, a mark is saved on it, so a restore still on its way names an older record and
// is refused. The mark names that record too, and the server refuses it if another tab has moved
// on, without touching the student that tab chose. Only a whole answer ends it.
const settleRestore = () => settling ??= (async()=>{
  try {
    const {before} = unsettled
    let found = await read()
    if (found.shown===before) {
      try {
        found = whole(await api('mark',{},{...within(8000),
          headers:{'Content-Type':'application/json','X-Orbit-Shown':before}}))
      } catch(err) {
        if (err.code!=='persona_changed') throw err
        // The record changed between the read and the mark. What is saved now is read again.
        found = await read()
      }
    }
    state = found
    showing(state.shown)
    dirty = false
    unsettled = null
  } finally {
    settling = null
  }
})()
const course = id => state.courses.find(c=>c.id===id)
const navigate = hash => { if (location.hash===hash) render(); else location.hash=hash }

async function render() {
  if (restoring) await restoring
  const current = ++turn
  dismiss()
  const autoplay = playSoon, start = startAt
  playSoon = false
  startAt = null
  const previous = player
  player = null
  if (previous) await previous.dispose()
  if (unsettled || dirty || !state || previous || ['','#today','#profile'].includes(location.hash)) {
    try {
      if (unsettled) {
        await settleRestore()
        // Said once it is known, by the redraw that shows it.
        if (current===turn) toast(t('samples.unknown'))
      } else {
        const snapshot = await read()
        if (current!==turn) return
        state = snapshot
        dirty = false
      }
    } catch {
      // A later redraw has taken over, and reads for itself.
      if (current!==turn) return
      dirty = true
      main.innerHTML = `<section class="page-lead"><h1>${t('app.loadError.title')}</h1>
        <p>${t('app.loadError.text')}</p><button class="button primary" data-retry>${t('common.tryAgain')}</button></section>`
      return
    }
  }
  if (current!==turn) return
  setLang(state.lang || 'en')
  showing(state.shown)
  $('.skip').textContent = t('app.skip')
  let [page,id,section] = location.hash.slice(1).split('/')
  const titles = {today:t('nav.dashboard'),courses:t('nav.courses'),explore:t('nav.explore'),profile:t('profile.title'),
    archive:t('archive.title')}
  if (page==='course' && course(id)) titles.course=course(id).title
  if (page==='watch') {
    const c = owner(state,id)
    if (c?.enrolled) titles.watch=findLesson(state,id).title
    else if (c) { location.replace('#course/'+c.id); return }
  }
  if (!Object.hasOwn(titles,page)) page='today'
  document.title = t('app.pageTitle',{page:titles[page]})
  document.body.dataset.page = page
  $('#top').innerHTML = navbar(state,page)
  main.className = 'shell '+page
  switch (page) {
    case 'courses': case 'explore': main.innerHTML=library(state,page==='explore'); break
    case 'profile': main.innerHTML=profile(state); break
    case 'course': main.innerHTML=courseView(state,course(id)); break
    case 'watch':
      player=mountPlayer(main,state,id,autoplay,updated=>{state=updated},
        /^\d+$/.test(section)?Number(section):null,start)
      break
    // An archive page keeps a search or a recording going, so it is taken down like a player. It is not a
    // film: it has no chapter to search from and nothing to save, so the header asks for those only if offered.
    case 'archive': player=id?mountArchiveItem(main,state,id,start??section??null):mountArchiveList(main,state); break
    default: main.innerHTML=today(state)
  }
  window.scrollTo(0,0)
  main.focus({preventScroll:true})
}

async function setPath(c,budget,answers={},questions=[]) {
  // An answer is a choice number. It goes with the name of the question as it was read, so one
  // rebuilt since is not marked against other words.
  const seen=Object.fromEntries(questions.filter(q=>q.id in answers).map(q=>[q.id,q.stamp]))
  const result = await api('path',{course:c.id,budget,answers,seen})
  state=result.state
  return result.results
}

function usePlan(c) {
  let budget = c.budget
  // The short films fit in a minute. A long course, such as a lecture series, needs a longer sitting.
  const choices=c.duration>600?[900,1800,null]:[30,60,null]
  const count=c.lessons.length
  const dlg=modal(`${modalTitle(t('plan.title'))}
    <p class="dialog-intro">${t('plan.intro',{title:e(c.title),duration:duration(c.duration)})}</p>
    <div class="time-options">${choices.map(s=>`<button class="choice" aria-pressed="${budget===s}" data-time="${s??''}">
      ${s===null?t('plan.noLimit'):duration(s)}</button>`).join('')}</div>
    <div class="hint"><b>${t('plan.know.title')}</b><p>${count===3?t('plan.know.text'):tn('plan.know.count',count)}</p></div>
    <div class="form-actions"><button class="button primary wide" data-entry>${t('plan.tryCheck')} ${icon('arrow',16)}</button>
      <button class="button plain wide" data-skip>${t('plan.skipCheck')}</button></div>`)
  $$('[data-time]',dlg).forEach(b=>b.onclick=()=>{
    budget=b.dataset.time?Number(b.dataset.time):null
    $$('[data-time]',dlg).forEach(node=>node.setAttribute('aria-pressed',String(b===node)))
  })
  const skip=$('[data-skip]',dlg)
  skip.onclick=()=>busy(skip,async()=>{
    await setPath(c,budget)
    dismiss()
    navigate('#course/'+c.id)
    toast(t('plan.ready'))
  })
  const start=$('[data-entry]',dlg)
  start.onclick=()=>busy(start,async()=>{
    const questions=await api('entry/'+c.id)
    if (start.isConnected && dlg.open) diagnose(c,budget,questions,0,{})
  })
}

function diagnose(c,budget,qs,i,answers,note='') {
  const q=qs[i]
  const last=i===qs.length-1
  const dlg=modal(`${modalTitle(t('entry.title'))}
    ${note?`<p class="dialog-intro" role="status">${e(note)}</p>`:''}
    <div class="step-row"><span>${t('entry.questionOf',{n:i+1,total:qs.length})}</span><span>${budget?duration(budget):t('entry.noTimeLimit')}</span></div>
    <div class="track"><i style="width:${100*(i+1)/qs.length}%"></i></div>
    <h3 class="question">${e(q.question)}</h3>
    <div class="option-list">${q.choices.map((choice,n)=>option('data-choice',n,choice,answers[q.id]===n)).join('')}</div>
    <div class="row-between quiz-actions"><button class="button plain" data-pass>${t('entry.skip')}</button>
      <button class="button primary" data-advance ${answers[q.id]===undefined?'disabled':''}>${t(last?'common.buildPath':'entry.next')} ${icon('arrow',16)}</button></div>
      ${i?`<button class="text-link" data-prev>${t('entry.previous')}</button>`:''}`)
  const next=$('[data-advance]',dlg)
  $$('[data-choice]',dlg).forEach(b=>b.onclick=()=>{
    answers[q.id]=Number(b.dataset.choice)
    $$('[data-choice]',dlg).forEach(node=>node.setAttribute('aria-pressed',String(b===node)))
    next.disabled=false
  })
  if (i) $('[data-prev]',dlg).onclick=()=>diagnose(c,budget,qs,i-1,answers)
  const advance=async()=>{
    if (!last) return diagnose(c,budget,qs,i+1,answers)
    let results
    try {results=await setPath(c,budget,answers,qs)}
    catch(err) {
      if(err.code!=='entry_changed')throw err
      // The check was rebuilt while it was open. Nothing was marked, and it starts again with
      // the questions as they are now. The reason is said inside the dialog, where it is read.
      const again=await api('entry/'+c.id)
      if(dlg.open && next.isConnected)diagnose(c,budget,again,0,{},err.message)
      return
    }
    if (!dlg.open || !next.isConnected) return
    const path=course(c.id).path
    const d=modal(`${modalTitle(t('entry.ready'))}
      <p class="dialog-intro">${path.length?tn('entry.suggest',path.length):t(course(c.id).fullPath.length?'entry.noFit':'entry.covered')}</p>
      <div class="results">${results.map(r=>`<div>${r.correct?chip('pass','check',t('entry.correct')):chip('warn','replay',t('entry.review'))}
        <b>${e(findLesson(state,r.lesson).title)}</b><p>${e(r.explanation)}</p>${r.counts?'':`<small>${t('entry.triedBefore')}</small>`}</div>`).join('')}</div>
      <button class="button primary wide" data-done>${t('entry.viewMap')} ${icon('arrow',16)}</button>`,'',()=>{
        if(location.hash==='#course/'+c.id) render()
      })
    $('[data-done]',d).onclick=()=>{dismiss();if(location.hash!=='#course/'+c.id)navigate('#course/'+c.id)}
  }
  next.onclick=()=>busy(next,advance)
  const pass=$('[data-pass]',dlg)
  pass.onclick=()=>busy(pass,async()=>{delete answers[q.id];await advance()})
}

function interests() {
  const dlg=modal(`${modalTitle(t('interests.title'))}
    <p class="dialog-intro">${t('interests.intro')}</p>
    ${interestChoices(state)}
    <div class="form-actions"><button class="button primary wide" data-save-interests>${t('interests.save')}</button>
    <button class="button plain wide" data-close>${t('common.cancel')}</button></div>`,'interests-dialog')
  const save=$('[data-save-interests]',dlg)
  save.onclick=()=>busy(save,async()=>{
    const selected=$$('input:checked',dlg).map(input=>input.value)
    const updated=await api('profile',{interests:selected})
    if(!dlg.open || !save.isConnected)return
    state=updated
    dismiss()
    await render()
    $('.starter .primary',main)?.focus({preventScroll:true})
    toast(t(selected.length?'interests.updated':'interests.cleared'))
  })
}

function search(here=false) {
  const place=player?.searchPoint?.()
  openSearch(state,(lesson,topic,snapshot,start)=>{
    dismiss()
    if(place?.lesson===lesson && player && !snapshot) {
      player.replayChapter(Number(topic),start===undefined?undefined:Number(start))
      return
    }
    if(snapshot)state=snapshot
    playSoon=true
    navigate('#watch/'+lesson+'/'+topic)
  },'',place,here)
}

function personaMenu(open, refocus=false) {
  const b=$('[data-personas]'), menu=$('#persona-menu')
  if(!b || menu.hidden===!open)return
  menu.hidden=!open
  b.setAttribute('aria-expanded',String(open))
  if(open)($('[aria-checked=true]',menu) || menu.firstElementChild).focus()
  else if(refocus)b.focus()
}

// The open lesson saves under the learner who watched it before the cookie changes hands.
async function switchTo(path, body, done) {
  if (restoring) await restoring
  const pos=scrollY, previous=player
  player=null
  // A new language redraws the lesson, or the archive item. It stays where it was, not at the place in the address.
  if(path==='language')startAt=previous?.time?.() ?? null
  if(previous)await previous.dispose()
  let ok=true
  try {state=await api(path,body)} catch {ok=false}
  await render()
  if(path==='language')window.scrollTo(0,pos)
  if(!ok)toast(t('nav.switchError'))
  else if(done)toast(done())
}

// Update the current page in place. An unsaved name or interest stays in the form.
function redraw(next, focus) {
  const page=document.body.dataset.page
  state=next
  setLang(state.lang || 'en')
  showing(state.shown)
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
  if(hidden)toast(t('suggest.hidden'),()=>setHidden(id,false))
  else toast(t('suggest.restored',{title:target.title}))
}

async function afterReview(next,message) {
  const current=turn
  try {
    const snapshot=next || await api('state')
    if(current!==turn)return
    redraw(snapshot,'[data-later],.answer-summary summary')
    if(message)toast(message)
    if(!next)toast(t('review.listChanged'))
  } catch(err){toast(err.message)}
}

document.addEventListener('submit', ev=>{
  if (ev.target.id!=='preferences') return
  ev.preventDefault()
  const fields=new FormData(ev.target)
  busy($('[type="submit"]',ev.target),async()=>{
    state=await api('profile',{name:fields.get('name'),interests:fields.getAll('topics'),signals:fields.has('signals')})
    await render()
    toast(t('profile.savedToast'))
  })
})
document.addEventListener('click', ev=>{
  const b=ev.target.closest('a,button')
  if(!b?.closest('.persona-wrap'))personaMenu(false)
  if(!b) return
  if (b.classList.contains('skip')) {ev.preventDefault();main.focus();return}
  const d=b.dataset
  if('personas' in d)personaMenu($('#persona-menu').hidden)
  if('persona' in d)busy(b,()=>switchTo('persona',{id:d.persona},()=>t('nav.nowViewing',{name:state.name || t('nav.learner')})))
  if('restoreSamples' in d){personaMenu(false);restoreSamples()}
  if('join' in d)joinDialog(state.sessions.find(s=>s.id===d.join))
  if('lang' in d && d.lang!==state.lang)busy(b,()=>switchTo('language',{lang:d.lang}))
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
  if('enrol' in d || 'start' in d) busy(b,async()=>{
    const c=d.start?owner(state,d.start):course(d.enrol)
    await setPath(c,null)
    const lid=d.start || course(c.id).path[0] || c.lessons[0].id
    playSoon=true
    navigate('#watch/'+lid)
  })
  if('reset' in d) {
    const dlg=modal(`${modalTitle(t('reset.title'))}
      <p class="dialog-intro">${t('reset.text')}${state.name?' '+t('reset.who',{name:e(state.name)}):''}</p>
      <div class="row-between"><button class="button soft" data-close>${t('reset.keep')}</button>
      <button class="button danger-fill" data-confirm>${t('reset.confirm')}</button></div>`)
    const confirm=$('[data-confirm]',dlg)
    confirm.onclick=()=>busy(confirm,async()=>{
      state=await api('reset',{confirm:true})
      dismiss()
      navigate('#today')
    })
  }
})
document.addEventListener('keydown',ev=>{
  const menu=$('#persona-menu')
  if(menu && !menu.hidden) {
    const items=$$('button,a',menu), i=items.indexOf(document.activeElement)
    if(ev.key==='Escape')personaMenu(false,true)
    else if(ev.key==='ArrowDown' || ev.key==='ArrowUp')items[(i+(ev.key==='ArrowDown'?1:items.length-1))%items.length].focus()
    else if(ev.key==='Tab'){personaMenu(false);return}
    else return
    ev.preventDefault()
    return
  }
  if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k' && !$('#dialog').open) {
    ev.preventDefault()
    if(!document.fullscreenElement)search()
  }
})
// Something changed in another tab: show what the server now has, and say why.
async function caughtUp(why) {
  state=null
  await render()
  // In the language of the student now on screen.
  toast(t(why))
}
window.addEventListener('orbit:persona',()=>caughtUp('error.code.persona_changed'))

// Restoring replaces what is saved for every student, so the dialog settles what that is before
// it can be confirmed: the film stops and its last save is finished, then the page reads what is
// saved for each student. Confirm sends exactly what was read. Anything saved in any tab after
// the read, before or after the click, makes the server refuse, and the learner is asked again.
function restoreSamples() {
  // One at a time: a restore that is waiting, or whose answer was lost, is settled first.
  if(restoring || unsettled)return
  const before=state.shown, opened=turn
  // This dialog's own hold on the film. Ending it never ends a hold a later dialog took.
  const grip=player?.hold?.()
  let seen=null, open=true, asking=false, restored=false
  // Closed without restoring: the hold ends and the film saves again.
  const settle=()=>{if(!open && !asking && !restored)grip?.release()}
  const dlg=modal(`${modalTitle(t('samples.title'))}
    <p class="dialog-intro">${t('samples.text')}</p>
    <div class="review-error" data-problem role="alert" hidden><p>${t('samples.readError')}</p>
      <button class="button soft" data-again>${t('common.tryAgain')}</button></div>
    <div class="row-between"><button class="button soft" data-close>${t('common.cancel')}</button>
    <button class="button primary" data-confirm disabled aria-busy="true">${t('samples.confirm')}</button></div>`,
    '',()=>{
      // Escape pressed twice gets past a locked dialog. While the request waits, it comes back.
      if(asking)return dlg.showModal()
      open=false
      settle()
      // Closed without a redraw: focus goes back to the menu button the dialog was opened from.
      if(!restored && turn===opened)$('[data-personas]')?.focus()
    })
  const confirm=$('[data-confirm]',dlg), problem=$('[data-problem]',dlg)
  const live=()=>open && turn===opened
  const read=async()=>{
    // Nothing is confirmed on an earlier read.
    seen=null
    confirm.disabled=true
    problem.hidden=true
    $('p',problem).textContent=t('samples.readError')
    confirm.setAttribute('aria-busy','true')
    try {
      await grip?.ready
      if(!live())return
      const found=await api('state')
      if(!live())return
      // Another tab moved this browser to its other student: this page is behind.
      if(found.shown!==before)return caughtUp('error.code.persona_changed')
      seen=found
      confirm.disabled=false
    } catch {
      // Said inside the dialog, with a way to try again: a message behind an open dialog is not
      // read out. Confirm stays off until a read has worked.
      if(live())problem.hidden=false
    } finally {
      if(live())confirm.removeAttribute('aria-busy')
      settle()
    }
  }
  read()
  $('[data-again]',dlg).onclick=read
  confirm.onclick=()=>busy(confirm,async()=>{
    if(!seen)return
    // The tab ends on the student it is showing, also when that one was started fresh.
    const here=seen.personas.find(p=>p.here).id
    asking=true
    problem.hidden=true
    // Until the answer is back the dialog stays up, so the page behind it is out of reach, and
    // the film stays held: nothing plays, nothing is saved, and a move to another page waits.
    // So nothing can be lost if the restore is refused, and nothing this page does refuses it.
    dlg.setAttribute('data-locked','')
    let answered, next
    restoring=new Promise(done=>{answered=()=>{restoring=null;done()}})
    try {
      // With a time limit, so a request that never comes back cannot keep the page waiting.
      next=await api('persona',{id:here,restore:true,
        was:Object.fromEntries(seen.personas.map(p=>[p.id,p.version ?? null]))},{signal:AbortSignal.timeout(15000)})
    } catch(err){
      asking=false
      dlg.removeAttribute('data-locked')
      if(err.code==='samples_changed'){
        answered()
        return caughtUp('error.code.samples_changed')
      }
      // Only a refusal Orbit itself words is an answer. A time limit that ran out, a lost
      // connection, a reply cut short or an error from something in between is not.
      if(!(err.known && err.status<500)){
        // No answer from Orbit itself: the restore may have happened, or may still happen. That
        // is settled from what is saved, before this page draws or plays anything again.
        unsettled={before}
        answered()
        await render()
        return
      }
      // Refused for a reason Orbit gave. Said inside the dialog if it is still there.
      answered()
      settle()
      if(!live() || err.code==='persona_changed')throw err
      $('p',problem).textContent=err.message
      problem.hidden=false
      return
    }
    // Everything saved was replaced, so a film on this page has nothing left to save.
    restored=true
    asking=false
    const left=player
    player=null
    if(left)await left.dispose(false)
    state=next
    showing(state.shown)
    answered()
    dismiss()
    navigate('#today')
    toast(t('samples.done'))
  })
}
window.addEventListener('hashchange',render)
render()
