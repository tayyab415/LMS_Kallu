import { escape as e } from '../shared.js'

const topics = { baseline: 'Bar lengths', rates: 'Totals and rates', trend: 'Changes over time' }

export function mount(root, task, ctx) {
  root.innerHTML = `<form class="chart-form">
    <p class="chart-note">${e(topics[task.skill])} · Try this from memory. A hint brings your next review closer.</p>
    <p class="chart-prompt" id="revision-question">${e(task.prompt)}</p>
    <div class="chart-options" role="radiogroup" aria-labelledby="revision-question">
      ${task.choices.map((text,i) => `<label class="chart-option">
        <input type="radio" name="revision" required value="${i}"><span>${e(text)}</span>
      </label>`).join('')}
    </div>
    <button type="submit" class="button primary">Check answer</button>
  </form>`
  root.querySelector('form').onsubmit = event => {
    event.preventDefault()
    const choice = new FormData(event.currentTarget).get('revision')
    if (choice !== null) return ctx.submit(Number(choice))
  }
}
