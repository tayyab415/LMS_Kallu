import {escape as e} from '../shared.js'

export function mount(root, task, ctx) {
  const {april, may, multiple, choices} = task
  const goal = multiple === 2 ? 'twice' : 'three times'
  root.innerHTML = `<form class="chart-form">
    <p class="chart-prompt">Make May’s bar ${goal} as long as April’s. Move the start of the axis.</p>
    <figure class="axis-demo">
      <figcaption>Items sold</figcaption>
      <div class="axis-plot">
        <span>April</span><div class="axis-rail"><i></i></div><strong>${e(april)}</strong>
        <span>May</span><div class="axis-rail"><i></i></div><strong>${e(may)}</strong>
        <div class="axis-ticks" aria-hidden="true"><span></span><span></span><span>${e(may)}</span></div>
      </div>
      <div class="axis-controls">
        <label for="axis-start">Axis starts at <strong></strong></label>
        <button type="button" class="text-link">Reset to zero</button>
      </div>
      <div class="axis-adjust">
        <button type="button" aria-label="Decrease axis start">−</button>
        <input type="range" id="axis-start" min="0" max="${e(april-1)}" step="1" value="0">
        <button type="button" aria-label="Increase axis start">+</button>
      </div>
      <p class="axis-readout" aria-live="polite" aria-atomic="true"></p>
    </figure>
    <div role="radiogroup" class="chart-options" aria-labelledby="axis-question">
      <h3 id="axis-question">How did sales change from April to May?</h3>
      ${choices.map((text, i) => `<label class="chart-option">
        <input type="radio" name="interpretation" value="${i}" required><span>${e(text)}</span></label>`).join('')}
    </div>
    <button type="submit" class="button primary">Check chart</button>
  </form>`
  const form = root.querySelector('form')
  const slider = form.querySelector('input[type=range]')
  const [decrease, increase] = form.querySelectorAll('.axis-adjust button')
  const [left, middle] = form.querySelectorAll('.axis-ticks span')
  const firstBar = form.querySelector('.axis-rail i')
  const value = form.querySelector('label strong')
  const readout = form.querySelector('.axis-readout')
  function update() {
    const start = slider.valueAsNumber
    const a = april - start
    const b = may - start
    firstBar.style.width = (100 * a / b) + '%'
    left.textContent = value.textContent = start
    middle.textContent = (start + may) / 2
    decrease.disabled = start === 0
    increase.disabled = start === april - 1
    readout.textContent = `Visible lengths · April ${a} ${a === 1 ? "unit" : "units"} · May ${b} units`
  }
  form.querySelector('.axis-controls button').onclick = () => { slider.value = 0; update() }
  decrease.onclick = () => { slider.stepDown(); update() }
  increase.onclick = () => { slider.stepUp(); update() }
  slider.oninput = update
  update()
  form.onsubmit = event => {
    event.preventDefault()
    const choice = new FormData(form).get('interpretation')
    if (choice !== null) return ctx.submit({start:slider.valueAsNumber, choice:Number(choice)})
  }
}
