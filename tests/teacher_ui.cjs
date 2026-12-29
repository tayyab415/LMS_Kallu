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
  // The estimate says what it is and is not, lists each topic Ravi has answered once, and never claims a certainty.
  const hindi = await p.locator('html').getAttribute('lang')==='hi'
  const estimate = p.locator('.estimate')
  assert.match(await estimate.locator('.small-note').innerText(),
    hindi ? /इस कक्षा पर इसकी जाँच अभी नहीं हुई है। यह अब तक के \d+ जवाबों पर टिका है।$/
      : /^How likely Ravi is .* It has not been checked on this class\. It rests on \d+ answers so far\.$/)
  const odds = await estimate.locator('tbody .chance').evaluateAll(cells=>cells.map(c=>c.lastChild.textContent.trim()))
  assert.ok(odds.length>=2 && odds.every(text=>(hindi ? /^10 में से लगभग [1-9]$/ : /^About [1-9] in 10$/).test(text)),odds.join())
  assert.equal(odds.length,new Set(await p.locator('.checks tbody th b').allTextContents()).size)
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
// A YouTube lecture has no clip or transcript on this server. The source panel credits the creator,
// links to the section's start on YouTube and shows the section notes under that name.
async function youtubeSource(p) {
  const lesson = (await call(p,'state')).courses.flatMap(c=>c.lessons).find(l=>l.source)
  assert.ok(lesson,'the catalogue has no YouTube lecture')
  const refusals = []
  const note = r=>{ if (r.status()>=400) refusals.push(r.status()+' '+r.url()) }
  p.on('response',note)
  await p.click('nav a[href="#questions"]')
  await ready(p,'#lesson')
  await p.selectOption('#lesson',lesson.id)
  await ready(p,'[data-key="'+lesson.id+'.0.quiz"]')
  await p.click('[data-key="'+lesson.id+'.0.quiz"]')
  await ready(p,'[data-item="'+lesson.id+'.0.quiz"]')
  const link = p.locator('.source .playback a')
  assert.equal(await link.getAttribute('href'),'https://www.youtube.com/watch?v='+lesson.source.video+'&t='+lesson.chapters[0].start+'s')
  assert.deepEqual([await link.getAttribute('target'),await link.getAttribute('rel')],['_blank','noopener'])
  assert.equal(await p.locator('.source video,.source [data-replay],.source .errors').count(),0)
  const hindi = await p.locator('html').getAttribute('lang')==='hi'
  const panel = await p.locator('.source').innerText()
  assert.ok(panel.includes(lesson.source.channel),'no creator credit in '+panel)
  assert.ok(panel.includes(hindi?'हिस्से के नोट्स':'Section notes'))
  assert.ok(!/transcript|ट्रांसक्रिप्ट/i.test(panel),'section notes are called a transcript: '+panel)
  assert.ok((await p.locator('.source .transcript').innerText()).includes(lesson.chapters[0].text.slice(0,40)))
  await screen(p,'youtube-source','.source .playback a')
  p.off('response',note)
  assert.deepEqual(refusals,[])
  console.log('✓',hindi?'hi':'en','YouTube lecture source: creator credit, link to the section, notes, no local media request')
}

// A report row can name a student who is no longer on the class list, for example after a restart
// with fewer simulated classmates. The page still draws, and shows that row as not on the list.
async function offTheList(p) {
  let name
  await p.route('**/api/teacher/class',async route=>{
    const response = await route.fetch()
    const data = await response.json()
    const row = data.sessions[0].attendance.rows[0]
    name = row.name
    row.student = 'm99'
    await route.fulfill({response,json:data})
  })
  await p.click('nav a[href="#overview"]')
  await ready(p,'.students')
  await p.click('nav a[href="#live"]')
  await ready(p,'article[data-session]')
  await p.click('.attendance summary')
  await ready(p,'.report table')
  const rows = p.locator('.report tbody tr')
  const total = await rows.count()
  assert.ok(total>=2)
  assert.equal((await rows.first().locator('th').innerText()).trim(),name)
  assert.match(await rows.first().locator('td').first().innerText(),/Not on the class list/)
  assert.equal(await p.locator('.report tbody b').count(),total-1)
  assert.match(await p.locator('.attendance summary small').innerText(),new RegExp('^'+(total-1)+' of '))
  await screen(p,'off-list','.report table')
  await p.unroute('**/api/teacher/class')
  console.log('✓ An attendance row for a student no longer on the class list is shown as not on the list')
}

// A connected provider makes a real meeting, shown as real. One that fails is said so, and nothing is saved.
// The provider is a stand-in on this machine (tests/provider_fake.py): the browser itself never calls it.
async function realMeetings(p) {
  const provider = mode=>fetch(process.env.ORBIT_FAKE_PROVIDER+'/control/'+mode,{method:'POST'})
  const open = async()=>{
    await p.click('nav a[href="#overview"]')
    await ready(p,'.students')
    await p.click('nav a[href="#live"]')
    await ready(p,'#schedule')
  }
  const accounts = async()=>(await p.locator('.connections li').allInnerTexts()).map(t=>t.replace(/\s+/g,' ').trim())
  const schedule = async title=>{
    await p.fill('#schedule [name=title]',title)
    await p.selectOption('#schedule [name=course]','maps')
    await p.fill('[name=date]',new Date(Date.now()+3*86400000).toISOString().slice(0,10))
    await p.fill('[name=start]','17:00')
    await p.click('#schedule button[type=submit]')
  }
  await open()
  const before = await p.locator('article').count()
  assert.deepEqual(await accounts(),['Zoom Not connected','Google Meet Not connected','Microsoft Teams Not connected'])
  assert.equal(await p.locator('.fetch').count(),0)
  await provider('on')
  await open()
  assert.deepEqual(await accounts(),['Zoom Connected','Google Meet Not connected','Microsoft Teams Not connected'])
  assert.match(await p.locator('.notice').innerText(),/connected account gets a real meeting/)
  assert.equal(await p.locator('#demo').innerText(),'Orbit will create a real Zoom meeting on the connected account.')
  await p.check('#schedule [value=teams]')
  assert.match(await p.locator('#demo').innerText(),/simulated Microsoft Teams link/)
  await p.check('#schedule [value=zoom]')
  await schedule('Slopes, live on Zoom')
  await ready(p,'article a.url')
  const made = p.locator('article',{hasText:'Slopes, live on Zoom'})
  assert.equal(await made.locator('a.url').getAttribute('href'),'https://us05web.zoom.us/j/85746065432?pwd=aBc.1')
  assert.equal(await made.locator('a.url').getAttribute('rel'),'noopener noreferrer')
  assert.match(await made.locator('.provider').innerText(),/Zoom\s*Real meeting/)
  assert.doesNotMatch(await made.innerText(),/Simulated link/)
  // The class scheduled before the account was connected keeps its placeholder and its label.
  assert.equal(await p.locator('article a.url').count(),1)
  assert.equal(await p.locator('article',{hasText:'Simulated link'}).count(),before)
  const invite = await (await p.request.get(new URL(await made.locator('[download]').getAttribute('href'),base).href)).text()
  assert.ok(invite.includes('us05web.zoom.us') && !invite.includes('simulated'))
  await screen(p,'real-meeting','article a.url')
  // Attendance straight from the provider, into the same table the report import fills.
  await made.locator('.attendance summary').click()
  await made.locator('.fetch button').click()
  await made.locator('.report table').waitFor()
  assert.deepEqual((await made.locator('.report tbody th').allInnerTexts()).map(t=>t.trim()),['Asha Verma','Ravi K'])
  assert.match(await made.locator('.report').innerText(),/Zoom report · 3 names[\s\S]+39[\s\S]+30[\s\S]+Not on the class list · Priya Iyer/)
  assert.equal(await made.locator('.attendance summary small').innerText(),'2 of 3 names matched')
  await screen(p,'fetched-attendance','.report table')
  // An account on Zoom's free plan: Zoom refuses attendance. The teacher reads why and the list already fetched stays.
  const refused = made.locator('.fetch .errors [role=alert]')
  await provider('free')
  await made.locator('.fetch button').click()
  await refused.waitFor()
  assert.equal((await refused.innerText()).trim(),'Zoom gives attendance only to an account on a paid plan (Pro or higher). Nothing was changed.')
  assert.deepEqual((await made.locator('.report tbody th').allInnerTexts()).map(t=>t.trim()),['Asha Verma','Ravi K'])
  await screen(p,'attendance-plan','.fetch .errors [role=alert]')
  // The provider fails: the teacher reads why, the form keeps what was typed and no class appears.
  await provider('down')
  await schedule('Summits, live on Zoom')
  await ready(p,'#schedule .errors [role=alert]')
  assert.equal((await p.locator('#schedule .errors').innerText()).trim(),
    'Zoom is not working right now (HTTP 500). Nothing was changed. Try again in a moment.')
  assert.equal(await p.inputValue('#schedule [name=title]'),'Summits, live on Zoom')
  assert.equal(await p.locator('article').count(),before+1)
  assert.equal((await call(p,'teacher/sessions')).sessions.length,before+1)
  await screen(p,'provider-error','#schedule .errors [role=alert]')
  await language(p,'hi')
  await ready(p,'#schedule')
  await schedule('Summits, live on Zoom')
  await ready(p,'#schedule .errors [role=alert]')
  assert.equal((await p.locator('#schedule .errors').innerText()).trim(),
    'Zoom अभी काम नहीं कर रहा है (HTTP 500)। कुछ नहीं बदला। थोड़ी देर बाद फिर कोशिश करें।')
  assert.deepEqual((await accounts())[0],'Zoom खाता जुड़ा है')
  assert.match(await made.locator('.provider').innerText(),/Zoom\s*असली मीटिंग/)
  await screen(p,'provider-error','#schedule .errors [role=alert]')
  await provider('free')
  await made.locator('.attendance summary').click()
  await made.locator('.fetch button').click()
  await refused.waitFor()
  assert.equal((await refused.innerText()).trim(),'Zoom हाज़िरी सिर्फ़ पेड प्लान (Pro या उससे ऊपर) वाले खाते को देता है। कुछ नहीं बदला।')
  await screen(p,'attendance-plan','.fetch .errors [role=alert]')
  await provider('down')
  await language(p,'en')
  await ready(p,'#schedule')
  // Deleting still works while the provider is down. The teacher is told the meeting is still there.
  const remove = made.locator('[data-remove]')
  await remove.click()
  await remove.click()
  await p.locator('#toast.visible').waitFor()
  assert.equal(await p.locator('#toast').innerText(),'Class deleted here. Its Zoom meeting was not cancelled and the link still works.')
  assert.equal(await p.locator('article').count(),before)
  await p.locator('#toast.visible').waitFor({state:'detached'})
  await provider('off')
  await open()
  assert.deepEqual(await accounts(),['Zoom Not connected','Google Meet Not connected','Microsoft Teams Not connected'])
  assert.equal(await p.locator('article a.url').count(),0)
  console.log('✓ A connected provider gives a real link and attendance. A failing one shows its error in English and Hindi and saves nothing')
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
  const enter = async()=>{
    await p.fill('input[name=code]',code)
    await p.press('input[name=code]','Enter')
    await ready(p,'#top .learner')
    assert.equal(await closed(),200)
  }
  // A sign-out that never reaches the server leaves the session open. The page stays and says so.
  await p.route('**/api/teacher/leave',route=>route.abort())
  await p.click('#top .learner')
  await ready(p,'#leave-error [role=alert]')
  assert.ok(p.url().startsWith(base+'teacher'),'a failed sign-out still left for the learner view')
  assert.equal(await p.locator('#leave-error [data-to="/"]').count(),1)
  await p.click('#top .leave')
  await ready(p,'#leave-error [data-leave]:not([data-to])')
  assert.equal((await p.locator('#leave-error [role=alert]').innerText()).trim(),'Couldn’t sign out. Your staff session is still open.')
  assert.deepEqual([await p.locator('#signin').count(),await p.locator('#top nav').count(),await p.locator('#leave-error').count()],[0,1,1])
  assert.equal(await closed(),200)
  await screen(p,'signout-failed','#leave-error')
  await language(p,'hi')
  await p.click('#top .leave')
  await ready(p,'#leave-error [role=alert]')
  assert.equal((await p.locator('#leave-error [role=alert]').innerText()).trim(),'साइन आउट नहीं हो पाया। आपका सत्र अभी खुला है।')
  await language(p,'en')
  await p.click('#top .leave')
  await ready(p,'#leave-error')
  await p.unroute('**/api/teacher/leave')
  // A second staff tab shows an answer key. Signing out here, from the retry, closes it there too.
  const other = await p.context().newPage()
  other.setDefaultTimeout(timeout)
  other.on('pageerror',err=>errors.push(err.message))
  const answers = async()=>{
    // The address is the same the second time, so the tab is reloaded to sign in again.
    await other.goto(base+'teacher#questions/phases/phases.0.quiz')
    await other.reload()
    await other.locator('.option.correct').waitFor()
  }
  const shut = async()=>{
    await other.locator('#signin').waitFor()
    assert.equal(await other.locator('.option,.queue,nav').count(),0,'the other staff tab kept its answers')
  }
  await answers()
  await p.click('#leave-error [data-leave]')
  await ready(p,'#signin')
  assert.equal(await p.locator('nav').count(),0)
  assert.equal(await closed(),403)
  await shut()
  // A session that ended without this tab hearing of it: the next staff request is refused, and the tab closes.
  await enter()
  await call(p,'teacher/leave',{})
  await p.click('nav a[href="#live"]')
  await ready(p,'#signin [role=alert]')
  assert.match(await p.locator('#signin [role=alert]').innerText(),/staff session ended/)
  assert.equal(await p.locator('nav').count(),0)
  await enter()
  await answers()
  await p.click('#top .learner')
  await p.waitForURL(base)
  assert.equal(await closed(),403)
  await shut()
  await other.close()
  console.log('✓ Sign out and Learner view end the staff session in every tab. A failed sign-out stays put and says so')
}

;(async()=>{
  const browser = await chromium.launch({headless:true,timeout,executablePath:process.env.CHROME || undefined})
  // One context, so the sign-out step can open a second staff tab in the same browser.
  const p = await (await browser.newContext({viewport:sizes[0],reducedMotion:'reduce'})).newPage()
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
    await youtubeSource(p)
    await liveWorkflow(p)
    await offTheList(p)
    await realMeetings(p)
    await language(p,'hi')
    await screen(p,'live','.scheduled article')
    await p.click('.attendance summary')
    await p.click('.recording summary')
    await screen(p,'attendance','.report table')
    await classScreens(p)
    await youtubeSource(p)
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
