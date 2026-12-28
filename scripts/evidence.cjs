/** Screenshots and a screen recording of both sides of the app. Run through scripts/evidence.py. */
const { chromium } = require('playwright-core')
const fs = require('node:fs')
const { ORBIT_URL:base, ORBIT_TEST_CODE:code } = process.env
if (!base || !code) throw Error('Use python scripts/evidence.py')
const out = 'reports/evidence'
const executablePath = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const only = process.argv.slice(2)
// YouTube plays a lecture only to a browser a person is driving. `real` opens a Chrome window and
// tries anyway; without it the two lecture-playing steps are skipped and everything else runs headless.
const real = only.includes('real')
const sleep = ms => new Promise(r=>setTimeout(r,ms))
fs.mkdirSync(out,{recursive:true})

const post = (page,path,body) => page.evaluate(async([path,body])=>{
  const r = await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  return r.json()},[path,body])
const settled = page => page.locator('main[aria-busy]').waitFor({state:'detached'})
async function shot(page,name,fullPage=false) {
  await page.evaluate(()=>document.fonts.ready)
  await page.locator('#toast.visible').waitFor({state:'detached'}).catch(()=>{})
  await page.screenshot({path:`${out}/${name}.png`,fullPage,animations:'disabled'})
  console.log('✓',name)
}
async function open(page,hash) {
  await page.goto(base+hash)
  await settled(page)
}
// The learner: two lecture courses, one film part-watched, one lecture section finished.
async function learner(page) {
  await page.goto(base,{waitUntil:'networkidle'})
  for (const course of ['linalg','laplace']) await post(page,'path',{course,budget:null})
  await post(page,'view',{lesson:'phases',position:21,ranges:[[0,21]]})
  await post(page,'section',{lesson:'la-vectors',topic:0})
  await page.reload({waitUntil:'networkidle'})
}
// The second section, so the first one (already finished) is behind the playhead and open for practice.
async function playLecture(page,seconds) {
  await open(page,'#watch/la-vectors')
  await page.locator('.lecture-frame iframe').waitFor()
  await page.waitForFunction(()=>document.querySelector('.timestamp b').textContent!=='0:00')
  await page.locator('#tab-transcript').click()
  await page.locator('.transcript-lines [data-cue="1"]').click()
  await page.locator('.stage:not(.paused)').waitFor()
  await sleep(seconds*1000)
}
async function explain(page) {
  if (!await page.locator('.stage.paused').count()) await page.locator('.ctrl-toggle').click()
  await page.locator('.stage.paused').waitFor()
  await page.locator('.pause-options [data-topics]:not([disabled])').click()
  await page.locator('.topic:not([disabled])').first().click()
  await page.locator('.explanation-dialog .beats li').nth(2).waitFor()
}
async function signIn(page,typed) {
  await page.goto(base+'teacher')
  const input = page.locator('input[name=code]')
  await input.waitFor()
  if (typed) await input.pressSequentially(code,{delay:120})
  else await input.fill(code)
  await input.press('Enter')
  await page.locator('.students').waitFor()
  await settled(page)
}
async function schedule(page) {
  await page.click('nav a[href="#live"]')
  await page.locator('#schedule').waitFor()
  await page.fill('#schedule [name=title]','Reading contour lines')
  await page.selectOption('#schedule [name=course]','maps')
  await page.fill('[name=date]',new Date(Date.now()+2*86400000).toISOString().slice(0,10))
  await page.fill('[name=start]','17:00')
  for (const id of ['meet','zoom']) await page.check('#schedule [value='+id+']')
  await page.click('#schedule button[type=submit]')
  await page.locator('article .url').first().waitFor()
  await settled(page)
}
async function attendance(page) {
  await page.click('.attendance summary')
  await page.selectOption('.attendance select','zoom')
  await page.setInputFiles('[name=file]','tests/fixtures/attendance/zoom_participants.csv')
  await page.click('.attendance button')
  await page.locator('.report table').waitFor()
  await page.locator('.attendance button[aria-busy]').waitFor({state:'detached'})
}

async function screenshots(browser) {
  const context = await browser.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce'})
  const page = await context.newPage()
  page.setDefaultTimeout(30000)
  await learner(page)
  await open(page,'#today')
  await page.locator('.course-order summary').click()
  await shot(page,'01-learner-dashboard',true)
  await open(page,'#course/linalg')
  await page.locator('.course-credit').waitFor()
  await shot(page,'02-course-with-lecture-credit')
  // The starter history has no clock. After three visits made here the order also uses the time away.
  for (const [lesson,position] of [['prism',6],['contours',5],['phases',24]])
    await post(page,'view',{lesson,position,ranges:[[position-4,position]]})
  await page.reload({waitUntil:'networkidle'})
  await open(page,'#today')
  await page.locator('.course-order summary').click()
  await shot(page,'15-why-this-order')
  if (real) {
    await playLecture(page,6)
    await shot(page,'03-lecture-playing')
    await explain(page)
    await shot(page,'04-lecture-explanation')
  }

  await signIn(page)
  await page.click('nav a[href="#overview"]')
  await page.locator('#totals:not([aria-busy]) b').first().waitFor()
  await shot(page,'05-teacher-class-of-12',true)
  await page.locator('[data-student] a').nth(4).click()
  await page.locator('.checks').waitFor()
  await settled(page)
  await shot(page,'06-teacher-one-student',true)
  await page.click('nav a[href="#questions"]')
  await page.locator('#lesson').waitFor()
  await page.selectOption('#lesson','phases')
  await page.locator('[data-item="phases.0.quiz"]').waitFor()
  await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
  await shot(page,'07-teacher-question-review')
  // A YouTube lecture has no local film: the panel credits the creator and links to the section.
  await page.selectOption('#lesson','la-vectors')
  await page.locator('[data-item="la-vectors.0.quiz"]').waitFor()
  await page.locator('.source .lecture-by').waitFor()
  await shot(page,'14-teacher-lecture-source')
  await schedule(page)
  await shot(page,'08-teacher-live-class',true)
  await attendance(page)
  await shot(page,'09-teacher-attendance',true)
  await page.click('[data-language="hi"]')
  await page.locator('html[lang=hi]').waitFor()
  await page.click('nav a[href="#overview"]')
  await page.locator('#totals:not([aria-busy]) b').first().waitFor()
  await settled(page)
  await shot(page,'10-teacher-class-hindi')

  // Back on the learner side the class the teacher booked is on the dashboard.
  await page.goto(base,{waitUntil:'networkidle'})
  await post(page,'language',{lang:'en'})
  await page.reload({waitUntil:'networkidle'})
  await open(page,'#today')
  await shot(page,'11-learner-sees-live-class')
  await post(page,'language',{lang:'hi'})
  await page.setViewportSize({width:390,height:844})
  await page.reload({waitUntil:'networkidle'})
  await open(page,'#today')
  await shot(page,'12-learner-dashboard-hindi-phone',true)
  await open(page,'#course/linalg')
  await page.locator('.course-credit').waitFor()
  await shot(page,'13-course-hindi-phone')
  await context.close()
}

async function recording(browser) {
  const folder = out+'/.video'
  fs.rmSync(folder,{recursive:true,force:true})
  const size = {width:1280,height:720}
  const context = await browser.newContext({viewport:size,recordVideo:{dir:folder,size}})
  const page = await context.newPage()
  page.setDefaultTimeout(30000)
  await learner(page)
  await open(page,'#today')
  await sleep(2500)
  await page.locator('.course-order summary').click()
  await page.locator('.course-order').scrollIntoViewIfNeeded()
  await sleep(2500)
  await open(page,'#course/linalg')
  await sleep(2500)
  if (real) {
    await playLecture(page,7)
    await explain(page)
    await sleep(3500)
  }
  await page.locator('[data-lang="hi"]').click()
  await page.locator('html[lang=hi]').waitFor()
  await sleep(2500)
  await page.locator('[data-lang="en"]').click()
  await page.locator('html[lang=en]').waitFor()
  await sleep(800)

  await signIn(page,true)
  await page.click('nav a[href="#overview"]')
  await page.locator('#totals:not([aria-busy]) b').first().waitFor()
  await sleep(2500)
  await page.mouse.wheel(0,500)
  await sleep(2500)
  await page.locator('[data-student] a').nth(4).click()
  await page.locator('.checks').waitFor()
  await sleep(3000)
  await page.click('nav a[href="#questions"]')
  await page.locator('#lesson').waitFor()
  await page.selectOption('#lesson','phases')
  await page.locator('[data-item="phases.0.quiz"]').waitFor()
  await sleep(2500)
  await page.click('[data-review=reject]')
  await page.locator('[name=reason]').pressSequentially('Needs a clearer example',{delay:40})
  await sleep(600)
  await page.click('#reject button[type=submit]')
  await page.locator('[data-review=approve]').waitFor()
  await sleep(2000)
  await schedule(page)
  await page.locator('article .url').first().scrollIntoViewIfNeeded()
  await sleep(3000)
  await attendance(page)
  await page.locator('.report table').scrollIntoViewIfNeeded()
  await sleep(3000)
  await page.goto(base,{waitUntil:'networkidle'})
  await open(page,'#today')
  await sleep(3500)
  const video = page.video()
  await context.close()
  fs.renameSync(await video.path(),out+'/walkthrough.webm')
  fs.rmSync(folder,{recursive:true,force:true})
  console.log('✓ walkthrough.webm')
}

;(async()=>{
  const browser = await chromium.launch({headless:!real,executablePath})
  try {
    if (!only.includes('video')) await screenshots(browser)
    if (!only.includes('shots')) await recording(browser)
  } finally {
    await browser.close()
  }
})().catch(err=>{console.error(err);process.exit(1)})
