import { escape as e } from '../shared.js'

const replies = {
  rose: 'It rose overall.',
  fell: 'It fell overall.',
  held: 'It ended where it started.',
  unsure: 'I’m unsure about the direction.'
}
const questions = {
  rose: 'Which points show whether it rose? How big was the change?',
  fell: 'Which points show whether it fell? How big was the change?',
  held: 'The line moves. How can I check whether it ended where it started?',
  unsure: 'Which two points would help us decide?'
}
const evidence = {
  last: 'Compare Wednesday and Thursday.',
  ends: 'Compare Monday and Thursday.',
  range: 'Compare the highest and lowest counts.',
  unsure: 'I’m unsure which points to compare.'
}

function options(name, choices, offset) {
  const items = Object.entries(choices)
  const rows = [...items.slice(offset, 3), ...items.slice(0, offset), items[3]]
  return rows.map(([key, label]) => `<label class="chart-option">
    <input required type="radio" name="${name}" value="${key}"><span>${e(label)}</span></label>`).join('')
}

function chart({subject, values}) {
  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday']
  const points = values.map((value, i) => [24 + i * 84, 112 - value * 90 / Math.max(...values)])
  const description = values.map((value, i) => days[i] + ' ' + value).join(', ')
  return `<figure class="teach-plot">
    <figcaption>${e(subject)}</figcaption>
    <svg viewBox="0 0 300 136" role="img" aria-label="${e(description)}">
      <path d="M24 114H276" stroke="var(--line)"/>
      <polyline points="${points.join(' ')}" fill="none" stroke="var(--primary)" stroke-width="2.5"/>
      ${points.map(([x,y], i) => `<circle cx="${x}" cy="${y}" r="4" fill="var(--primary)"/>
        <text x="${x}" y="${y-10}">${e(values[i])}</text>
        <text x="${x}" y="130">${days[i].slice(0,3)}</text>`).join('')}
    </svg>
  </figure>`
}

export function mount(root, task, ctx) {
  const [first, second, previous, last] = task.values
  const verb = last < previous ? 'fell' : 'rose'
  root.innerHTML = `<form class="chart-form teach-form" autocomplete="off">
    ${chart(task)}
    <p class="teach-quote"><b>Mira</b> “The line ${verb} at the end, so the count ${verb} overall.”</p>
    <div data-teach-start class="chart-form">
      <fieldset><legend class="chart-prompt">What would you tell Mira about Monday to Thursday?</legend>
        <div class="chart-options">${options('claim', replies, first % 3)}</div>
      </fieldset>
      <button type="submit" class="button primary">See Mira’s question</button>
    </div>
    <div data-teach-next class="chart-form" hidden>
      <div class="teach-reply"><p><b>You</b> <span></span></p>
        <button type="button" class="text-link" data-teach-edit>Edit reply</button></div>
      <p class="teach-quote" tabindex="-1"><b>Mira</b> <span></span></p>
      <fieldset disabled><legend class="chart-prompt">Show Mira how to check.</legend>
        <div class="chart-options">${options('evidence', evidence, second % 3)}</div>
        <label class="teach-amount">How big was the change?
          <input name="change" type="text" inputmode="numeric" pattern="[0-9]{1,3}" maxlength="3"
            title="Enter a whole number from 0 to 999." aria-describedby="teach-amount-note">
        </label>
        <p id="teach-amount-note" class="chart-note">Use 0 for no change. Leave blank if unsure.</p>
      </fieldset>
      <details>
        <summary>Practise explaining in your own words</summary>
        <label>How could you help Mira read the next chart?
          <textarea rows="3" maxlength="600" autocomplete="off" spellcheck="false" aria-describedby="teach-note"></textarea>
        </label>
        <p class="chart-note" id="teach-note">Your draft stays on this screen. Only the choices and number are checked.</p>
      </details>
      <button class="button primary" type="submit">Check my explanation</button>
    </div>
  </form>`
  const form = root.querySelector('form')
  const start = form.querySelector('[data-teach-start]')
  const next = form.querySelector('[data-teach-next]')
  const question = next.querySelector('.teach-quote')
  next.querySelector('[data-teach-edit]').onclick = () => {
    next.hidden = true
    next.querySelector('fieldset').disabled = true
    start.hidden = false
    start.querySelector(':checked').focus()
  }
  form.onsubmit = event => {
    event.preventDefault()
    const {claim, evidence, change} = form.elements
    if (next.hidden) {
      next.querySelector('.teach-reply span').textContent = replies[claim.value]
      question.querySelector('span').textContent = '“' + questions[claim.value] + '”'
      start.hidden = true
      next.hidden = false
      next.querySelector('fieldset').disabled = false
      question.focus()
      return
    }
    return ctx.submit({claim: claim.value, evidence: evidence.value,
      change: change.value === '' ? null : Number(change.value)})
  }
}
