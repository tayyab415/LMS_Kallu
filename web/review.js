import { $, $$, api, busy, dismiss, escape as e, findLesson, icon, modal, modalTitle, time } from './shared.js'

const action=(row, name) => `<button class="button primary" data-later="${row.lesson}" data-topic="${row.topic}"
   aria-label="${e(name)} for ${e(row.title)}">${e(name)} ${icon('arrow',16)}</button>`

export function dueNow(state, all=false) {
  const rows=state.review.due
  if(!rows.length)return ''
  if(all)return `<section class="review-queue panel">
    <h2>Ready for another try</h2>
    <p class="small-note">A day has passed since your last check. Try each idea in a different situation.</p>
    ${rows.map(row=>`<div class="queued">
      <div><b>${e(row.title)}</b><small>${e(findLesson(state,row.lesson).title)}</small></div>
      ${action(row,'Review')}</div>`).join('')}</section>`
  const first=rows[0]
  return `<section class="review-now panel">
    <i class="tone">${icon('replay',21)}</i>
    <div><h2>Ready for a new question?</h2><p>${e(first.title)} · ${e(findLesson(state,first.lesson).title)}</p></div>
    <div class="due-actions">${rows.length>1?`<a class="text-link" href="#profile">View all ${rows.length}</a>`:''}
      ${action(first,'Try it now')}</div>
  </section>`
}

export function answers({results,hints}) {
  if(!results.first.total && !results.retry.total && !results.later.total)return ''
  return `<details class="answer-summary panel"><summary>Practice history</summary>
    <p class="small-note">Correct answers out of the questions you tried. Each new topic you practise gets one later review, a day after your last try.</p>
    <dl>${[['first','First tries'],['retry','Follow-ups'],['later','Later reviews']].map(([id,label])=>{
      const {correct,total}=results[id]
      return `<div><dt>${label}</dt><dd>${total?correct+' / '+total:'None yet'}</dd></div>`
    }).join('')}</dl>
    <p class="small-note">${results.later.total?`You opened the lesson hint on ${hints} of ${results.later.total} later reviews. `:''}You can always use the video as a reference.</p>
  </details>`
}

export async function openReview(button,update) {
  const fromDialog=button.closest('dialog')
  const data={lesson:button.dataset.later,topic:Number(button.dataset.topic)}
  const ask=action=>api('later',{...data,action})
  let question
  try {question=await ask('start')} catch(err) {
    if(err.status!==400)throw err
    if(fromDialog?.open && button.isConnected)dismiss()
    await update()
    return
  }
  if(!button.isConnected || Boolean(fromDialog)!==$('#dialog').open)return
  const dlg=modal(`${modalTitle('Review from memory')}
    <p class="review-topic">${icon('replay',17)} ${e(question.title)}</p>
    <h3 class="question">${e(question.question)}</h3>
    <div class="option-list">${question.choices.map((text,n)=>`<button class="option" aria-pressed="false" data-choice="${n}">
      <i>${String.fromCharCode(65+n)}</i>${e(text)}</button>`).join('')}</div>
    <div class="review-tools">
      <button class="text-link" data-hint ${question.hint?'hidden':''}>${icon('bulb',17)} Show a hint</button>
      <button class="text-link" data-snooze>Ask me tomorrow</button>
    </div>
    <div class="lesson-hint" role="status" ${question.hint?'':'hidden'}>${e(question.hint)}</div>
    <button class="button primary wide" data-mark disabled>Check answer</button>
    <p class="quiz-footer">Try it from memory if you can. We’ll record this separately, including whether you opened the hint.</p>
    <p role="alert" class="review-error"></p>`,'later-dialog')
  const submit=$('[data-mark]',dlg), hint=$('[data-hint]',dlg), snooze=$('[data-snooze]',dlg)
  const choices=$$('[data-choice]',dlg)
  let selected
  const active=()=>dlg.open && submit.isConnected
  function pending(flag) {
    choices.forEach(b=>b.disabled=flag)
    hint.disabled=snooze.disabled=flag
    submit.disabled=flag || selected===undefined
  }
  function handle(node, fn) {
    node.onclick=async()=>{
      if(node.disabled)return
      pending(true)
      try {await fn()} catch(err) {
        if(!active())return
        if(err.status===400){dismiss();update();return}
        $('.review-error',dlg).textContent=err.message
      } finally {if(active())pending(false)}
    }
  }
  choices.forEach((b,i)=>b.onclick=()=>{
    selected=i
    choices.forEach((c,j)=>c.setAttribute('aria-pressed',String(i===j)))
    submit.disabled=false
  })
  handle(hint,async()=>{
    const note=await ask('hint')
    if(!active())return
    const panel=$('.lesson-hint',dlg)
    hint.hidden=true
    panel.hidden=false
    panel.textContent=note.text
    panel.tabIndex=-1
    panel.focus()
  })
  handle(snooze,async()=>{
    const state=await ask('snooze')
    if(active())dismiss()
    update(state,'We’ll ask you again tomorrow.')
  })
  handle(submit,async()=>{
    const result=await api('check',{id:question.id,choice:selected})
    if(!active()){update(result.state);return}
    const {correct,answer,explanation,quote,state,hintUsed}=result
    const next=state.review.due[0]
    update(state)
    modal(`${modalTitle(correct?'That’s right':'Let’s look at the difference')}
      <p class="review-topic">${icon('checkCircle',16)} Review saved${hintUsed?' with a hint':''}</p>
      <div class="result ${correct?'pass':''}">
        ${correct?'':`<p>You picked ${e(question.choices[selected])}</p>`}
        <h3>${e(question.choices[answer])}</h3>
        <p>${e(explanation)}</p>
        <details><summary>Lesson evidence</summary><p>“${e(quote)}”</p></details>
      </div>
      <div class="form-actions">
        <a class="button soft wide" href="#watch/${data.lesson}/${data.topic}" data-play>${icon('replay',17)} Replay from ${time(result.evidence.start)}</a>
        ${next?action(next,'Next question'):''}
        <button class="button ${next?'plain':'primary'} wide" data-close>Done</button>
      </div>`,'later-dialog',()=>{
        // Only restore focus. The state behind the result was already updated.
        if(!dlg.open)($('[data-later],.answer-summary summary') || $('#main')).focus({preventScroll:true})
      })
    $('[data-play]',dlg).onclick=dismiss
    const again=$('[data-later]',dlg)
    if(again)again.onclick=ev=>{
      ev.stopPropagation()
      busy(again,()=>openReview(again,update))
    }
  })
}
