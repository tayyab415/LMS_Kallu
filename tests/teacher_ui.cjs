/** A real staff session, one learner session and the local browser's media player. */
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { ORBIT_URL:base, ORBIT_TEST_CODE:code } = process.env
if (!base || !code) throw Error('Use .venv/bin/python tests/run_teacher_ui.py')
const timeout = Number(process.env.ORBIT_TIMEOUT || 90000)
const out = '.local/shots/teacher'
fs.mkdirSync(out,{recursive:true})
const errors = []
const sizes = [{width:1440,height:900},{width:390,height:844}]
let scans = 0

async function ready(page,selector) {
  await page.locator(selector).first().waitFor({state:'visible'})
  await page.locator('main[aria-busy]').waitFor({state:'detached'})
}
async function screen(page,name,selector) {
  await ready(page,selector)
  const language = await page.locator('html').getAttribute('lang')
  await page.evaluate(()=>document.fonts.ready)
  await page.locator('#toast.visible').waitFor({state:'detached'})
  for (const size of [...sizes,{width:320,height:720}]) {
    await page.setViewportSize(size)
    await page.evaluate(()=>window.scrollTo(0,0))
    const title = language+'-'+name+'-'+size.width
    const overflow = await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
    assert.ok(overflow<=1,title+' overflows by '+overflow)
    if (size.width===320) continue
    const path = out+'/'+title
    await page.screenshot({path:path+'.png',animations:'disabled'})
    if (await page.evaluate(()=>document.documentElement.scrollHeight>innerHeight+2)) {
      await page.screenshot({path:path+'-full.png',fullPage:true,animations:'disabled'})
    }
    const violations = await page.evaluate(async()=>{
      const r = await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
      return r.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>[n.target,n.failureSummary])}))
    })
    scans++
    if (violations.length) {
      console.error(title,JSON.stringify(violations))
      errors.push(title+' accessibility')
    }
  }
  await page.setViewportSize(sizes[0])
  console.log('✓',language,name)
}
async function language(p,lang) {
  await p.click('[data-language="'+lang+'"]')
  await p.locator('html[lang="'+lang+'"] [data-language="'+lang+'"][aria-pressed=true]').waitFor()
  await p.locator('main[aria-busy]').waitFor({state:'detached'})
}
async function call(p,path,data) {
  const response = await p.request.fetch(base+'api/'+path,data?{method:'POST',data}:{})
  assert.ok(response.ok(),path+' '+response.status())
  return response.json()
}
async function signIn(p) {
  await p.goto(base+'teacher')
  await screen(p,'signin','#signin')
  await language(p,'hi')
  await p.reload()
  await screen(p,'signin','html[lang=hi] #signin')
  await language(p,'en')
  const input = p.locator('input[name=code]')
  await input.fill('000000')
  await input.press('Enter')
  await ready(p,'#signin [role=alert]')
  assert.equal(await input.inputValue(),'000000')
  assert.equal(await input.evaluate(i=>i.selectionEnd-i.selectionStart),6)
  assert.equal(await p.locator('nav').count(),0)
  await input.fill(code)
  await input.press('Enter')
  await ready(p,'.students')
  console.log('✓ Wrong code refused, correct code accepted')
}
async function classScreens(p) {
  await p.click('nav a[href="#overview"]')
  await screen(p,'overview','#totals:not([aria-busy]) b')
  const rows = p.locator('[data-student]')
  assert.equal(await rows.count(),2)
  assert.match(await rows.nth(0).innerText(),/Asha/)
  assert.match(await rows.nth(1).innerText(),/Ravi/)
  assert.notEqual(...await p.locator('.next b').allTextContents())
  assert.equal(await p.locator('.next small').count(),2)
  await p.locator('[data-student=ravi] a').press('Enter')
  await screen(p,'student','.checks')
  assert.match(await p.locator('h1').innerText(),/Ravi/)
  assert.equal(await p.locator('.pair>div').count(),2)
  assert.ok(await p.locator('.checks .correct-text').count()>=4)
  await p.click('[href="#compare"]')
  await screen(p,'compare','.comparison')
  assert.equal(await p.locator('.comparison thead th').count(),2)
  assert.ok(await p.locator('.comparison .differs').count()>=3)
}
async function questions(p) {
  await p.click('nav a[href="#questions"]')
  await ready(p,'#lesson')
  await p.selectOption('#lesson','phases')
  await ready(p,'[data-item="phases.0.quiz"]')
  await p.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
  await screen(p,'questions','.queue')
  await p.setViewportSize(sizes[1])
  await p.click('[data-key="phases.1.quiz"]')
  await ready(p,'[data-item="phases.1.quiz"]')
  await p.waitForFunction(()=>document.querySelector('video')?.readyState>=2 && !document.querySelector('video').seeking)
  await screen(p,'source','.source')
}
async function reviewWorkflow(p) {
  const lesson = await call(p,'teacher/questions?lesson=phases')
  const {start,end} = lesson.chapters[1]
  const video = p.locator('video')
  assert.ok(Math.abs(await video.evaluate(v=>v.currentTime)-start)<0.3)
  await video.evaluate(v=>{v.playbackRate=4})
  await p.click('[data-replay]')
  await p.waitForFunction(t=>document.querySelector('video').currentTime>t+0.25,start)
  await p.waitForFunction(()=>document.querySelector('video').paused)
  assert.ok(Math.abs(await video.evaluate(v=>v.currentTime)-end)<0.5)
  await p.click('[data-review=reject]')
  await p.fill('[name=reason]','Needs a clearer example')
  await p.click('#reject button[type=submit]')
  await ready(p,'[data-review=approve]')
  await p.click('.tabs [href$="/rejected"]')
  await ready(p,'.tabs [aria-current][href$="/rejected"]')
  assert.equal(await p.locator('.queue a').count(),1)
  await p.click('[data-review=approve]')
  await ready(p,'.review-page>.panel')
  await p.click('.tabs [href$="/draft"]')
  await ready(p,'.tabs [aria-current][href$="/draft"]')
  await p.click('.tabs [href$="/approved"]')
  await ready(p,'.tabs [aria-current][href$="/approved"]')
  assert.equal(await p.locator('[data-key="phases.1.quiz"] .pass').count(),1)
  await p.selectOption('#lesson','winds')
  await ready(p,'[data-item="winds.0.quiz"]')
  const original = (await call(p,'teacher/questions?lesson=winds')).chapters[0].items[0]
  await p.click('[data-review=edit]')
  await screen(p,'edit','#edit')
  assert.match(await p.locator('#edit .notice').innerText(),/replaces the Hindi version/)
  assert.equal(await p.locator('#edit [name=answer]').count(),0)
  const question = 'Air moves from east to west. What is the name of this wind?'
  const explanation = 'Winds take their names from where they start. This one starts in the east.'
  const choices = ['West wind','South wind','East wind']
  await p.fill('[name=question]',question)
  for (let i=0;i<3;i++) await p.fill('[name=choice'+i+']',choices[i])
  await p.fill('[name=explanation]',explanation)
  await p.click('#edit button[type=submit]')
  await p.getByText(question,{exact:true}).waitFor()
  await call(p,'persona',{id:'ravi'})
  await call(p,'language',{lang:'en'})
  const quiz = await call(p,'study',{lesson:'winds',topic:0,kind:'quiz',at:8})
  assert.equal(quiz.question,question)
  assert.deepEqual(quiz.choices,choices)
  assert.ok(!('answer' in quiz))
  const choice = (original.answer+1)%3
  const result = await call(p,'check',{id:quiz.id,choice})
  assert.equal(result.answer,original.answer)
  assert.equal(result.explanation,explanation)
  await p.click('[data-review=reject]')
  await p.fill('[name=reason]','Revise the choices')
  await p.click('#reject button[type=submit]')
  await ready(p,'[data-item="winds.0.quiz"] .fail')
  // Ravi missed that question, so its approved follow-up is still his to try. The withdrawn one is not shown again.
  const after = await p.request.post(base+'api/study',{data:{lesson:'winds',topic:0,kind:'quiz',at:8}})
  assert.equal(after.status(),200)
  const followUp = await after.json()
  assert.ok(followUp.followUp && followUp.question!==question)
  await call(p,'language',{lang:'hi'})
  await call(p,'persona',{id:'asha'})
  await p.click('nav a[href="#overview"]')
  await ready(p,'#totals:not([aria-busy]) b')
  assert.ok((await p.locator('.topics').innerText()).includes(choices[choice]))
  await p.click('[data-student=ravi] a')
  await ready(p,'.checks')
  assert.ok((await p.locator('.checks .chosen').first().innerText()).includes(choices[choice]))
  await p.click('.checks .moment a >> nth=0')
  await ready(p,'[data-item="winds.0.quiz"]')
  console.log('✓ Source boundaries, filters, reject/approve, learner edit and fixed answer, recorded choices')
}
async function liveWorkflow(p) {
  await call(p,'teacher/sessions',{title:'Booked by mistake',course:'sky',start:'2031-01-06T10:00',minutes:30,provider:'meet'})
  await p.click('nav a[href="#live"]')
  await ready(p,'#schedule')
  // Deleting asks once more in place.
  const remove = p.locator('article',{hasText:'Booked by mistake'}).locator('[data-remove]')
  await remove.click()
  assert.equal(await remove.innerText(),'Delete this class and its attendance?')
  assert.equal(await p.locator('article').count(),1)
  await remove.click()
  await p.locator('article').waitFor({state:'detached'})
  assert.deepEqual((await call(p,'teacher/sessions')).sessions,[])
  await p.locator('#toast.visible').waitFor({state:'detached'})
  await p.fill('#schedule [name=title]','Reading contour lines')
  await p.selectOption('#schedule [name=course]','maps')
  const tomorrow = new Date(Date.now()+2*86400000).toISOString().slice(0,10)
  await p.fill('[name=date]',tomorrow)
  await p.fill('[name=start]','17:00')
  for (const id of ['meet','teams','zoom']) await p.check('#schedule [value='+id+']')
  await p.click('#schedule button[type=submit]')
  await ready(p,'article .url')
  assert.match(await p.locator('article').innerText(),/Simulated link/)
  const [download] = await Promise.all([p.waitForEvent('download'),p.click('article [download]')])
  assert.match(download.suggestedFilename(),/\.ics$/)
  assert.match(fs.readFileSync(await download.path(),'utf8'),/BEGIN:VEVENT[\s\S]+Reading contour lines[\s\S]+END:VEVENT/)
  await screen(p,'live','.scheduled article')
  await p.click('.attendance summary')
  // A report with a heading row and nobody in it: the message names that, not the provider.
  await p.fill('.attendance [name=csv]','Name (Original Name),Join Time,Leave Time,Duration (Minutes)\n')
  await p.click('.attendance button')
  await ready(p,'.attendance .errors [role=alert]')
  assert.equal((await p.locator('.attendance .errors').innerText()).trim(),'No participants were found in that file.')
  const folder = 'tests/fixtures/attendance/'
  const fixtures = fs.readdirSync(folder).filter(f=>f.endsWith('.csv'))
  assert.equal(fixtures.length,3)
  async function upload(name,file) {
    const provider = name.split('_')[0]
    await p.selectOption('.attendance select',provider)
    await p.setInputFiles('[name=file]',file)
    const [reply] = await Promise.all([p.waitForResponse(r=>r.url().endsWith('/attendance')),p.click('.attendance button')])
    const result = await reply.json()
    assert.equal(result.format,provider)
    await ready(p,'.report table')
    await p.locator('.attendance button[aria-busy]').waitFor({state:'detached'})
    const report = await p.locator('.report').innerText()
    for (const row of result.matched) assert.ok(report.includes(row.name))
    for (const name of result.unmatched) assert.ok(report.includes(name))
    assert.deepEqual(await p.locator('.report b').allTextContents(),['Asha','Ravi'])
  }
  for (const name of fixtures) {
    await upload(name,folder+name)
    if (name.startsWith('teams')) {
      const buffer = Buffer.from('\ufeff'+fs.readFileSync(folder+name,'utf8'),'utf16le')
      await upload(name,{name,mimeType:'text/csv',buffer})
    }
  }
  await p.click('.recording summary')
  await p.selectOption('.recording select','contours')
  await p.click('.recording button')
  await ready(p,'.attached:not(:empty)')
  assert.equal((await call(p,'state')).sessions[0].recordingLesson,'contours')
  await screen(p,'attendance','.report table')
  console.log('✓ Scheduled class, calendar invite, all three fixtures, UTF-16 Teams, recording')
}

// Signing out, or leaving for the learner view, ends the staff session in this browser.
async function signOut(p) {
  const closed = async()=>(await p.request.get(base+'api/teacher/class')).status()
  // On a phone Sign out shares the first row with the languages, in both languages.
  for (const lang of ['hi','en']) {
    await language(p,lang)
    for (const width of [390,320]) {
      await p.setViewportSize({width,height:800})
      const [a,b] = await Promise.all(['#top .languages','#top .leave'].map(s=>p.locator(s).boundingBox()))
      assert.ok(Math.abs(a.y+a.height/2-b.y-b.height/2)<4 && b.x+b.width<=width,lang+' sign out wraps at '+width)
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),lang+' header overflows at '+width)
    }
  }
  await p.setViewportSize(sizes[0])
  assert.equal(await closed(),200)
  await p.click('#top .leave')
  await ready(p,'#signin')
  assert.equal(await p.locator('nav').count(),0)
  assert.equal(await closed(),403)
  await p.fill('input[name=code]',code)
  await p.press('input[name=code]','Enter')
  await ready(p,'#top .learner')
  assert.equal(await closed(),200)
  await p.click('#top .learner')
  await p.waitForURL(base)
  assert.equal(await closed(),403)
  console.log('✓ Sign out and Learner view both end the staff session')
}

;(async()=>{
  const browser = await chromium.launch({headless:true,timeout,executablePath:process.env.CHROME || undefined})
  const p = await browser.newPage({viewport:sizes[0],reducedMotion:'reduce'})
  p.setDefaultTimeout(timeout)
  p.on('pageerror',err=>errors.push(err.message))
  p.on('request',r=>{ if (!r.url().startsWith(base)) errors.push('External request '+r.url()) })
  p.on('console',msg=>{ if (msg.type()==='error' && !msg.text().includes('Failed to load resource')) errors.push(msg.text()) })
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  try {
    await signIn(p)
    await classScreens(p)
    await questions(p)
    await reviewWorkflow(p)
    await liveWorkflow(p)
    await language(p,'hi')
    await screen(p,'live','.scheduled article')
    await p.click('.attendance summary')
    await p.click('.recording summary')
    await screen(p,'attendance','.report table')
    await classScreens(p)
    await questions(p)
    await p.click('[data-review=edit]')
    await screen(p,'edit','#edit')
    await signOut(p)
    assert.deepEqual(errors,[])
    console.log('✓ '+scans+' WCAG A/AA axe scans clear. No external requests or browser errors.')
  } catch(error) {
    console.error(p.url(),errors,await p.locator('main').innerText().then(t=>t.slice(0,350)))
    await p.screenshot({path:out+'/failed.png',fullPage:true})
    throw error
  } finally { await browser.close() }
})().catch(error=>{console.error(error);process.exitCode=1})
