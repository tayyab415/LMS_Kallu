import { escape as e, icon } from '../shared.js'

const topics = {baseline:'Bar heights', rates:'Totals and rates', trend:'Trends over time'}
const activities = {
  experiment:'Experiment', diagnosis:'Quick check', teach:'Teach it back',
  mission:'Mission', revision:'Review',
}
const markers = {
  hinted:['bulb','blue'], no_hint_recorded:['check','green'],
  unknown_help:['check','blue'], revisit:['replay','gold'],
  unscored:['pen','blue'], untested:['clock',''],
}

function result(attempt) {
  const score = attempt.correct === null ? 'Unscored' : attempt.correct ? 'Correct' : 'Incorrect'
  const hint = attempt.helped === null ? 'Hint use unknown' : attempt.helped ? 'Hint opened' : 'No hint recorded'
  return `${score} · ${hint}`
}

function attemptsList(attempts, offset) {
  return `<ol>${attempts.map((a, i) => {
    const index = offset + i
    const label = index === 0 ? 'First saved try' : `Try ${index + 1}`
    return `<li><b>${label} · ${e(activities[a.kind] || 'Practice')}</b>
      <span>${result(a)}</span></li>`
  }).join('')}</ol>`
}

function skillRow({skill, status, attempts}) {
  const [mark, tone] = markers[status]
  const last = attempts.at(-1)
  const row = `<i class="tone ${tone}">${icon(mark, 17)}</i>
    <span><b>${e(topics[skill])}</b><small>${last ? result(last) : 'No saved attempts'}</small></span>`
  if (!last) return `<div class="chart-record-row">${row}</div>`
  const start = Math.max(0, attempts.length - 3)
  return `<details>
    <summary class="chart-record-row">${row}${icon('down', 17)}</summary>
    <div class="chart-record-log">
      ${start ? `<details><summary>Earlier tries (${start})</summary>
        ${attemptsList(attempts.slice(0, start), 0)}</details>` : ''}
      ${attemptsList(attempts.slice(start), start)}
    </div>
  </details>`
}

export function mount(root, data) {
  const count = data.skills.reduce((sum, s) => sum + s.attempts.length, 0)
  root.innerHTML = `<div class="chart-record">
    ${data.skills.map(skillRow).join('')}
    <p>${count ? 'Open a topic to see your saved tries. Only hints opened here are recorded.'
      : 'Your latest result for each topic will appear here.'}</p>
    ${count >= 120 ? '<p>Showing the last 120 attempts across these topics.</p>' : ''}
  </div>`
}
