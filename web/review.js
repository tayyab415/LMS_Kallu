import { $, $$, api, busy, chip, dismiss, escape as e, findLesson, icon, modal, modalTitle, option, time } from './shared.js'
import { t } from './i18n.js'

const said = item => item.lang ? `lang="${item.lang}"` : ''
const action=(row, name, cls='soft') => `<button class="button ${cls}" data-later="${row.lesson}" data-topic="${row.topic}"
   aria-label="${t('review.actionFor',{action:e(name),title:e(row.title)})}">${e(name)}</button>`

export function dueNow(state, all=false, alone=true) {
  const rows=state.review.due
  if(!rows.length)return ''
  if(all)return `<section class="review-queue panel">
    <div><h2>${t('review.due')}</h2><p class="small-note">${t('review.ready.text')}${
      state.review.estimated?' '+t('review.order.text'):''}</p></div>
    <div class="queue-rows">${rows.map((row,i)=>`<div class="queued">
      <div><b>${e(row.title)}</b><small>${e(findLesson(state,row.lesson).title)}</small></div>
      ${action(row,t('review.reviewNow'),i?'soft':'primary')}</div>`).join('')}</div></section>`
  const first=rows[0]
  return `<section class="review-now panel ${alone?'alone':''}">
    <div><h2>${t('review.due')}</h2><p><b>${e(first.title)}</b> · ${e(findLesson(state,first.lesson).title)}</p></div>
    <div class="due-actions">${rows.length>1?`<a class="text-link" href="#profile">${t('review.viewAll',{n:rows.length})}</a>`:''}
      ${action(first,t('review.reviewNow'))}</div>
  </section>`
}

export function answers({results,hints}) {
  if(!results.first.total && !results.retry.total && !results.later.total)return ''
  return `<details class="answer-summary panel"><summary>${t('review.history.title')}</summary>
    <p class="small-note">${t('review.history.text')}</p>
    <dl>${['first','retry','later'].map(id=>{
      const {correct,total}=results[id]
      return `<div><dt>${t('review.history.'+id)}</dt><dd>${total?t('common.nOf',{n:correct,total}):t('review.history.none')}</dd></div>`
    }).join('')}</dl>
    <p class="small-note">${results.later.total?t('review.history.hints',{hints,total:results.later.total})+' ':''}${t('review.history.video')}</p>
    <p class="small-note">${t('profile.note')}</p>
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
  const dlg=modal(`${modalTitle(t('review.title'))}
    <p class="review-topic">${e(question.title)}</p>
    <h3 class="question" ${said(question)}>${e(question.question)}</h3>
    <div class="option-list" ${said(question)}>${question.choices.map((text,n)=>option('data-choice',n,text)).join('')}</div>
    <div class="review-tools">
      <button class="text-link" data-hint ${question.hint?'hidden':''}>${t('review.hint')}</button>
      <button class="text-link" data-snooze>${t('review.snooze')}</button>
    </div>
    <div class="lesson-hint" role="status" ${said(question)} ${question.hint?'':'hidden'}>${e(question.hint)}</div>
    <button class="button primary wide" data-mark disabled>${t('common.checkAnswer')}</button>
    <p class="quiz-footer">${t('review.footer')}</p>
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
    update(state,t('review.snoozed'))
  })
  handle(submit,async()=>{
    const result=await api('check',{id:question.id,choice:selected})
    if(!active()){update(result.state);return}
    const {correct,answer,explanation,quote,state,hintUsed}=result
    const next=state.review.due[0]
    update(state)
    modal(`${modalTitle(t(correct?'common.thatsRight':'review.difference'))}
      <p class="review-topic">${t(hintUsed?'review.savedHint':'review.saved')}</p>
      <div class="result ${correct?'pass':''}">
        <p class="verdict">${correct?chip('pass','check',t('status.passed')):chip('warn','replay',t('profile.missed.title'))}</p>
        ${correct?'':`<p><span class="answer-label">${t('quiz.yourAnswer')}</span> ${e(question.choices[selected])}</p>`}
        <p><span class="answer-label">${t('quiz.correctAnswer')}</span> <b>${e(question.choices[answer])}</b></p>
        <p ${said(result)}>${e(explanation)}</p>
        <blockquote ${said(result)}>“${e(quote)}”</blockquote>
      </div>
      <div class="form-actions">
        <a class="button soft wide" href="#watch/${data.lesson}/${data.topic}" data-play>${icon('replay',16)} ${t('common.replayFrom',{time:time(result.evidence.start)})}</a>
        ${next?action(next,t('review.next'),'primary'):''}
        <button class="button ${next?'plain':'primary'} wide" data-close>${t('review.done')}</button>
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
