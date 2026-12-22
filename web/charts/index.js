import { $, $$, api, escape as e, icon, duration, toast } from '../shared.js'
import * as experiment from './experiment.js'
import * as diagnosis from './diagnosis.js'
import * as teach from './teach.js'
import * as mission from './mission.js'
import * as revision from './revision.js'
import { mount as profile } from './profile.js'

const activities = {
  experiment: [experiment, 'Move the axis', 'Change how a chart looks without changing sales.', 'sliders'],
  diagnosis: [diagnosis, 'Compare two groups', 'Decide when to use a count or a rate.', 'layers'],
  teach: [teach, 'Teach it back', 'Help Mira check a claim about a trend.', 'bulb'],
  mission: [mission, 'Award a grant', 'Check two reports and defend your decision.', 'flag'],
  revision: [revision, 'Review a skill', 'Return to a topic with a new question.', 'replay']
}
const topics = {baseline:'Bar charts', rates:'Counts and rates', trend:'Trends'}
const back = (href, title) => `<a class="back" href="${href}">${icon('back',17)} ${title}</a>`
const date = seconds => new Date(seconds*1000).toLocaleString(undefined,
  {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})

function reviewLink(data) {
  const next = data.reviews[0]
  if (!next) return ''
  return next.due <= data.now ?
    `<a href="#charts/revision" class="button primary">${icon('replay',18)} Review ${e(topics[next.skill].toLowerCase())}</a>` :
    `<p class="chart-note">Next review · ${e(topics[next.skill])} · ${date(next.due)}</p>`
}

export async function showRecord(root) {
  const data = await api('charts')
  root.innerHTML = `<h2>Reading charts practice</h2><div data-record></div>${reviewLink(data)}
    <a class="text-link" href="#charts">Open practice ${icon('arrow',16)}</a>`
  profile($('[data-record]', root), data.profile)
}

function steps({plan,budget}) {
  if (!plan.steps.length) return '<p>No suggested step fits right now. Choose a longer session or try any activity.</p>'
  return `<p class="chart-note">Allow ${duration(budget-plan.remaining)} at normal speed, including estimated practice time.</p>
    <ol class="chart-route">${plan.steps.map((s,i)=>
      `<li><a href="${e(s.href)}" ${s.href.startsWith('#watch/')?'data-play':''}>
        <span>${i+1}</span><div><b>${e(s.label)}</b>${plan.steps[i-1]?.reason===s.reason?'':'<small>'+e(s.reason)+'</small>'}</div>
        <strong>${duration(s.seconds)}</strong></a></li>`).join('')}</ol>`
}

async function hub(root) {
  const data = await api('charts')
  root.innerHTML = `${back('#course/data','Reading charts')}
    <div class="chart-header"><h1>Chart practice</h1><p>Choose a challenge or follow your plan below.</p></div>
    <div class="chart-grid" role="group" aria-label="Choose a challenge">${Object.entries(activities).filter(([k])=>k!=='revision').map(([k,[,title,desc,symbol]])=>
      `<a class="panel" href="#charts/${k}"><i>${icon(symbol,23)}</i><div><h3>${title}</h3>
      <p class="chart-note">${desc}</p></div>${icon('chevron',17)}</a>`).join('')}</div>
    <div class="chart-layout">
      <section class="panel chart-block">
        <h2>Your next steps</h2>
        <form class="chart-budget"><label for="seconds">Time available now, in seconds</label>
          <div><input type="number" min="1" max="86400" id="seconds" value="${data.budget}" required>
          <button class="button soft">Update plan</button></div></form>
        <div aria-live="polite" data-route>${steps(data)}</div>
      </section>
      <section class="panel chart-block"><h2>Practice record</h2><div data-record></div>${reviewLink(data)}</section>
    </div>`
  profile($('[data-record]',root), data.profile)
  const form = $('.chart-budget',root)
  form.onsubmit = async ev => {
    ev.preventDefault()
    const button = $('button',form)
    button.disabled = true
    try {
      const updated = await api('charts',{action:'budget',seconds:Number($('#seconds',form).value)})
      $('[data-route]',root).innerHTML = steps(updated)
    } catch(err) { toast(err.message) }
    finally { button.disabled = false }
  }
}

async function exercise(root, kind) {
  const [module, title] = activities[kind]
  const {task,token,hint,hasHint} = await api('charts',{kind,action:'start'})
  if (!task) {
    root.innerHTML = back('#charts','Chart practice')+'<h1>No reviews due yet</h1><p>Check your practice record for the next review.</p>'
    return
  }
  root.innerHTML = `<div class="chart-work">${back('#charts','Chart practice')}
    <div class="chart-header"><h1>${title}</h1><p>Open-book practice · This won’t change your course grade.</p></div>
    <section class="panel chart-block">
      <div data-body></div>
      <div data-assist>${hint ? e(hint) : hasHint ? `<button class="text-link" data-hint>${icon('bulb',18)} Show hint</button>` : ''}</div>
      <div data-result tabindex="-1" hidden></div>
    </section></div>`
  const body = $('[data-body]',root), assist = $('[data-assist]',root), output = $('[data-result]',root)
  let waiting = false, done = false
  async function request(action, answer) {
    if (waiting || done) return
    waiting = true
    body.inert = true
    assist.inert = true
    try {
      const response = await api('charts',{kind,token,action,answer})
      if (action==='hint') {
        assist.setAttribute('role','status')
        assist.textContent = response.hint
        return
      }
      const {result,helped,reviews} = response
      done = true
      $$('input, button, select, textarea',body).forEach(control=>control.disabled=true)
      assist.hidden=true
      const next = reviews.find(r=>r.skill===result.skill)
      output.hidden=false
      output.innerHTML=`<h2>${result.correct===true?'Correct':result.correct===false?'Worth another look':'More evidence needed'}</h2>
        <p>${e(result.feedback)}</p>
        <p class="chart-note">${helped?'Hint opened':'No hint recorded'}${next?' · Next review '+date(next.due):''}</p>
        <div><a class="button primary" href="#charts">See updated plan ${icon('arrow',17)}</a>
        ${kind!=='revision'?'<button class="button soft" data-again>Try another</button>':''}</div>`
      const again = $('[data-again]',root)
      if (again) again.onclick=()=>openCharts(root,kind)
      output.focus()
      return result
    } catch(err) {
      toast(err.message)
    } finally {
      body.inert=false
      assist.inert=false
      waiting=false
    }
  }
  if ($('[data-hint]',root)) $('[data-hint]',root).onclick=()=>request('hint')
  module.mount(body,task,{submit:answer=>request('submit',answer)})
}

export async function openCharts(root, kind) {
  root.innerHTML='<p class="loading" role="status">Opening practice…</p>'
  try {
    if (Object.hasOwn(activities,kind)) await exercise(root,kind)
    else await hub(root)
    if(root.isConnected) {window.scrollTo(0,0); $('h1',root).tabIndex=-1; $('h1',root).focus({preventScroll:true})}
  } catch(err) {
    root.innerHTML=back('#course/data','Reading charts')+`<p role="alert">${e(err.message)}</p>`
  }
}
