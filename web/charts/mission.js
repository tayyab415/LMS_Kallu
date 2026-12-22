import {escape as e} from '../shared.js'

function options(name, title, labels) {
  return `<fieldset class="mission-choice"><legend>${title}</legend><div class="chart-options">
    ${labels.map((label,i)=>`<label class="chart-option">
      <input required name="${name}" value="${i}" type="radio"><span>${e(label)}</span></label>`).join('')}
  </div></fieldset>`
}

export function mount(root, task, ctx) {
  const scale=Math.max(...task.rows.flatMap(r=>r.months.map(([n])=>n)))
  root.innerHTML=`<form class="chart-form mission-form">
    <p class="chart-prompt">${e(task.brief)}</p>
    <figure class="mission-report">
      <figcaption>Training report <span>January to March</span></figcaption>
      <div class="mission-controls" role="group" aria-label="Compare by">
        <button type="button" aria-pressed="true">Finishers</button>
        <button type="button" aria-pressed="false">Completion rate</button>
      </div>
      <table><thead><tr><th scope="col">Month</th>${task.rows.map(r=>`<th scope="col">${e(r.name)}</th>`).join('')}</tr></thead>
      <tbody></tbody></table>
      <p class="chart-note" aria-live="polite"></p>
    </figure>
    ${options('action','Where should the grant go?', task.actions)}
    ${options('reason','Which comparison backs your decision?', task.reasons)}
    <button class="button primary" type="submit">Check my decision</button>
  </form>`
  const form=root.querySelector('form')
  const buttons=form.querySelectorAll('.mission-controls button')
  function draw(rates) {
    buttons.forEach((button,i)=>button.setAttribute('aria-pressed',String(Boolean(i)===rates)))
    form.querySelector('table').setAttribute('aria-label',rates?'Completion rate by centre':'Finishers out of enrolled learners by centre')
    form.querySelector('tbody').innerHTML=['Jan','Feb','Mar'].map((month,i)=>
      `<tr><th scope="row">${month}</th>${task.rows.map(({months})=>{
        const [n,total]=months[i], pct=Math.round(100*n/total)
        return `<td>${rates?e(pct)+'%':e(n)+' of '+e(total)}
          <div aria-hidden="true"><i style="width:${rates?pct:100*n/scale}%"></i></div></td>`
      }).join('')}</tr>`).join('')
    form.querySelector('.chart-note').textContent=rates?
      'Share of enrolled learners who finished. Bars run from 0 to 100%.':
      `Finished out of all enrolled. Bars run from 0 to ${scale} finishers.`
  }
  draw(false)
  buttons.forEach((button,i)=>button.onclick=()=>draw(i===1))
  form.onsubmit=ev=>{
    ev.preventDefault()
    const data=new FormData(form)
    if (data.has('action') && data.has('reason')) {
      return ctx.submit({action:Number(data.get('action')),reason:Number(data.get('reason'))})
    }
  }
}
