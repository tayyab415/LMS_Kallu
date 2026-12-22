import { escape as e } from '../shared.js'

export function mount(root, task, ctx) {
  function show(first = null, previous = null) {
    const initial = first === null
    const q = initial ? task.first : task.probes[first]
    root.innerHTML = `<form class="chart-form">
      <p class="chart-note" tabindex="-1">Question ${initial ? 1 : 2} of 2${initial ? '' :
        ' · First answer: ' + e(task.first.choices[first])}</p>
      <h2 id="attendance-prompt" class="chart-prompt">${e(q.prompt)}</h2>
      <table class="attendance-rows" aria-label="Workshop attendance">
        <thead><tr><th scope="col">Session</th><th scope="col">Booked</th><th scope="col">Attended</th></tr></thead>
        <tbody>${q.rows.map(([attended, booked], i) =>
          `<tr><th scope="row">${i ? 'Evening' : 'Morning'}</th><td>${e(booked)}</td><td>${e(attended)}</td></tr>`
        ).join('')}</tbody>
      </table>
      <div class="chart-options" role="radiogroup" aria-labelledby="attendance-prompt">
        ${q.choices.map((label, i) =>
          `<label class="chart-option"><input type="radio" required name="attendance" value="${i}" ${previous === i ? 'checked' : ''}><span>${e(label)}</span></label>`
        ).join('')}
      </div>
      <div class="attendance-buttons">
        <button type="submit" class="button primary">${initial ? 'Next question' : 'Check both answers'}</button>
        ${initial ? '' : '<button type="button" class="text-link">Change first answer</button>'}
      </div>
    </form>`
    const form = root.querySelector('form')
    if (!initial || previous !== null) form.querySelector('.chart-note').focus()
    if (!initial) form.querySelector('.text-link').onclick = () => show(null, first)
    form.onsubmit = event => {
      event.preventDefault()
      const choice = Number(form.elements.attendance.value)
      if (initial) show(choice)
      else return ctx.submit({first, second: choice})
    }
  }
  show()
}
