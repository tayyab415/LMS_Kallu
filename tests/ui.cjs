/** Real events and native video in an isolated, offline learner instance. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const base=process.env.ORBIT_URL
// A loaded machine needs longer than the default: ORBIT_TIMEOUT=30000 python tests/run_ui.py
const patience=Number(process.env.ORBIT_TIMEOUT)
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base)throw Error('Run python3 tests/run_ui.py')
const out='output/playwright'
fs.mkdirSync(out,{recursive:true})
const audit=[]
const errors=[]
// Refusals a test provokes on purpose, by status.
const expected=[]
// A refusal a step is about to provoke, as "status path". Each entry excuses one response.
const provoked=new Set()
const browserArgs=fs.existsSync(executablePath)?{executablePath}:{}
const local=p=>new URL(p,base).toString()
const path=name=>out+'/'+name+'.png'
const step=name=>console.log('✓ '+name)

async function pageFor(browser,width,height,touch=false){
  const page=await browser.newPage({viewport:{width,height},hasTouch:touch,isMobile:touch,reducedMotion:'reduce'})
  page.setDefaultTimeout(patience||6500)
  page.on('pageerror',err=>errors.push(err.message))
  page.on('request',req=>{if(!req.url().startsWith(base))errors.push('External request: '+req.url().split('?')[0])})
  page.on('response',res=>{
    if(res.status()<400)return
    const planned=res.status()===409 || provoked.delete(res.status()+' '+new URL(res.url()).pathname)
    ;(planned?expected:errors).push(res.status()+' '+res.url())
  })
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  return page
}

async function screen(page,name,check=true){
  await page.evaluate(()=>document.fonts.ready)
  assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1),name+' overflows horizontally')
  await page.screenshot({path:path(name),fullPage:true,animations:'disabled'})
  if(!check)return
  const violations=await page.evaluate(async()=>{
    const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
    return r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>[n.target,n.failureSummary])}))
  })
  if(violations.length)console.log(name,'accessibility',violations.map(v=>v.id+'/'+v.nodes.length))
  audit.push({name,violations})
}

// Waits until the page has neither sent the app a request nor had an answer from it for a third
// of a second. waitForLoadState('networkidle') does not: on a page that was idle once it answers
// at once.
const lastTraffic=new WeakMap(), openRequests=new WeakMap()
function watch(page){
  const open=new Set()
  openRequests.set(page,open)
  const note=(request,ended)=>{
    if(!request.url().includes('/api/'))return
    lastTraffic.set(page,Date.now())
    if(ended)open.delete(request); else open.add(request)
  }
  page.on('request',r=>note(r,false))
  for(const event of ['requestfinished','requestfailed'])page.on(event,r=>note(r,true))
  lastTraffic.set(page,Date.now())
  return page
}
// Quiet for 350 ms with no request to the app still on its way. A request the browser never
// reports as ended, which happens, stops counting after 3 s of quiet. This is for "the page has
// finished what it was doing". A step that needs one answer in particular waits for that answer.
async function settled(page){
  assert.ok(lastTraffic.has(page),'settled() needs a page passed through watch()')
  for(;;){
    const quiet=Date.now()-lastTraffic.get(page)
    if(quiet>=350 && (!openRequests.get(page).size || quiet>=3000))return
    await new Promise(next=>setTimeout(next,50))
  }
}
const state=page=>page.evaluate(async()=>await (await fetch('/api/state')).json())
// Waits for an async test in the page. waitForFunction cannot: it takes the promise an async
// test returns as a yes, at once. A page that is loading again is asked again.
const eventually=async(page,test,arg)=>{
  const end=Date.now()+(patience || 10000)
  for(;;){
    if(await page.evaluate(test,arg).catch(()=>false))return
    if(Date.now()>end)throw Error('Still not true: '+test)
    await new Promise(next=>setTimeout(next,100))
  }
}
async function checkSearchLines(page, until=null){
  const chapters=new Map((await state(page)).courses.flatMap(c=>c.lessons.map(l=>[l.id,l.chapters])))
  const buttons=page.locator('[data-moment]')
  assert.ok(await buttons.count()>0)
  for(const button of await buttons.all()){
    const lesson=await button.getAttribute('data-moment')
    const ch=chapters.get(lesson)[Number(await button.getAttribute('data-topic'))]
    if(until!==null)assert.ok(ch.end<=until)
    const line=button.locator('.search-line')
    assert.equal(await line.count(),1)
    const expected=[...ch.text.split(/(?<=[.!?])\s+/).map(s=>`“${s}”`),`On screen ${ch.visual}`]
    assert.ok(expected.includes(await line.textContent()))
  }
}
const wait=async(page,sel)=>page.locator(sel).first().waitFor({state:'visible'})
const movie=async(page)=>page.waitForFunction(()=>document.querySelector('#film')?.readyState>=2)
const time=page=>page.locator('#film').evaluate(v=>v.currentTime)
const press=(p,key)=>p.keyboard.press(key)
const paused=p=>p.waitForFunction(()=>document.querySelector('#film').paused)
const playing=p=>p.waitForFunction(()=>!document.querySelector('#film').paused)
async function position(p,secs) {
  await p.waitForFunction(t=>Math.abs(document.querySelector('#film').currentTime-t)<.4,secs)
}
async function desktop(page){
  await page.goto(base)
  await wait(page,'h1')
  assert.equal(await page.locator('h1').textContent(),'Welcome back, Asha')
  assert.equal(await page.locator('.course-card').count(),6)
  assert.equal(await page.evaluate(()=>document.fonts.check('500 16px "Google Sans"')&&document.fonts.check('400 16px "Google Sans Flex"')),true)
  await screen(page,'dashboard')
  await press(page,'Control+k')
  await page.fill('.search-input input','prism')
  assert.equal(await page.locator('.found a').count(),1)
  await press(page,'Escape')
  await page.click('.feature [data-play]')
  await movie(page)
  await playing(page)
  await press(page,'k')
  await paused(page)
  assert.ok(Math.abs(await time(page)-13)<2,'resumed at saved time')
  await screen(page,'player')
  await page.hover('.peek-button')
  await wait(page,'#peek-details')
  assert.match(await page.locator('#peek-details').textContent(),/When shadows line up/)
  await page.mouse.move(10,10)
  await press(page,'Home')
  await position(page,0)
  assert.ok(await page.locator('.pause-tools [data-quiz]').isDisabled())
  await press(page,'ArrowRight')
  await position(page,5)
  await press(page,'l')
  await position(page,15)
  await press(page,'j')
  await position(page,5)
  await press(page,'5')
  await position(page,15)
  await press(page,'ArrowLeft')
  await position(page,10)
  await page.waitForFunction(()=>document.querySelector('.pause-note').textContent==='Paused at 0:10')
  await press(page,'.')
  assert.ok(await time(page)>10)
  await press(page,',')
  await press(page,'m')
  assert.ok(await page.locator('#film').evaluate(v=>v.muted))
  await press(page,'m')
  await press(page,'ArrowDown')
  assert.ok(Math.abs(await page.locator('#film').evaluate(v=>v.volume)-.95)<.01)
  await press(page,'ArrowUp')
  await press(page,'c')
  await wait(page,'.subtitles')
  await press(page,'c')
  await press(page,'>')
  assert.equal(await page.locator('#film').evaluate(v=>v.playbackRate),1.25)
  await press(page,'<')
  await page.click('[data-action=speed]')
  await page.click('[data-rate="1.5"]')
  assert.equal(await page.locator('#film').evaluate(v=>v.playbackRate),1.5)
  await press(page,'t')
  await wait(page,'.theatre')
  await press(page,'t')
  await page.locator('#stage').focus()
  await press(page,'f')
  await page.waitForFunction(()=>!!document.fullscreenElement || !!document.querySelector('#stage.expanded'))
  await press(page,'f')
  await page.waitForFunction(()=>!document.fullscreenElement && !document.querySelector('#stage.expanded'))
  await page.locator('#stage').focus()
  await press(page,'Space')
  await playing(page)
  await press(page,'Space')
  await paused(page)
  await press(page,'?')
  await wait(page,'.key-guide')
  await press(page,'Escape')
  step('Playback, resume, chapter availability, hover, volume, captions, speed, frame, seek, fullscreen and theatre keys')
  await page.locator('#stage').focus()
  await press(page,'5')
  await position(page,15)
  await page.click('[data-tab=practice]')
  const practice=page.locator('#pane-practice [data-quiz]')
  await practice.focus()
  for(const t of [16,21,15]){
    await page.locator('#film').evaluate((v,t)=>{v.currentTime=t},t)
    await page.waitForFunction(s=>document.querySelector('.pause-note').textContent==='Paused at 0:'+s,t)
    assert.ok(await practice.evaluate(el=>el===document.activeElement),'seeking removed practice focus')
  }
  await page.click('.pause-tools [data-quiz]')
  await wait(page,'[data-option]')
  assert.equal(await page.locator('[data-option]').count(),3)
  assert.ok(await page.locator('[data-submit]').isDisabled())
  await page.click('[data-option="1"]')
  const prompt=await page.locator('.question').textContent()
  await screen(page,'quiz')
  await page.click('.pause-tools [data-topics]')
  await page.click('button[data-explain="0"]')
  await wait(page,'.beats li')
  assert.equal(await page.locator('.beats li').count(),3)
  assert.deepEqual(await page.locator('.beats li b').allTextContents(),['Look closely','Why it works','Try it out'])
  assert.equal(await page.locator('video.explanation').count(),0,'the clip waits to be asked for')
  // Focus is in the explanation, so the lesson's keys stay with the lesson only when it has focus.
  assert.ok(await page.evaluate(()=>document.activeElement.closest('.explanation-dialog')!==null))
  await press(page,'k')
  await press(page,'Space')
  await page.waitForTimeout(250)
  assert.ok(await page.locator('#film').evaluate(v=>v.paused),'a key pressed in the explanation started the lesson')
  assert.equal(await page.evaluate(()=>document.querySelector('dialog').open),false,'the explanation covered the film')
  assert.ok(await page.locator('#film').evaluate(v=>v.paused && v.getBoundingClientRect().height>300))
  const [film,cards]=await Promise.all(['#stage','.explanation-dialog'].map(s=>page.locator(s).boundingBox()))
  assert.ok(cards.x>=film.x+film.width && cards.y<film.y+film.height,'step cards are not beside the film')
  assert.ok(await page.locator('.explanation-dialog img.still').evaluate(i=>i.complete && i.naturalWidth>0 && i.alt.length>0))
  await screen(page,'explanation-cards')
  await page.click('[data-clip]')
  await wait(page,'video.explanation')
  assert.equal(await page.locator('[data-worked]').count(),0)
  assert.match(await page.locator('.source-note').innerText(),/Guided replay/)
  await page.waitForFunction(()=>document.querySelector('video.explanation')?.readyState>=2)
  assert.equal(await page.locator('video.explanation').evaluate(v=>v.duration),18)
  await page.click('[data-step="1"]')
  await page.waitForFunction(()=>document.querySelector('video.explanation').currentTime>=6)
  assert.equal(await page.locator('.timed [aria-current=step]').getAttribute('data-step'),'1')
  await page.locator('video.explanation').evaluate(v=>{v.currentTime=8.8;v.pause()})
  await screen(page,'source-replay')
  await press(page,'Escape')
  await wait(page,'.question')
  assert.equal(await page.locator('.question').textContent(),prompt)
  assert.equal(await page.locator('[data-option="1"]').getAttribute('aria-pressed'),'true')
  assert.equal(await page.locator('[data-submit]').isEnabled(),true)
  await page.click('[data-tab=transcript]')
  await page.click('[data-cue="2"]')
  await playing(page)
  await press(page,'k')
  await paused(page)
  await page.click('[data-tab=practice]')
  assert.equal(await page.locator('.question').textContent(),prompt)
  assert.equal(await page.locator('[data-option="1"]').getAttribute('aria-pressed'),'true')
  await page.click('[data-submit]')
  await wait(page,'.result')
  assert.equal(await page.locator('.option.correct').count(),1)
  await wait(page,'.chosen-note')
  await screen(page,'quiz-feedback')
  await page.click('.feedback [data-explain]')
  await page.click('[data-clip]')
  await wait(page,'video.explanation')
  await page.waitForFunction(()=>document.querySelector('video.explanation').readyState>=2)
  const clip=await page.locator('video.explanation').evaluate(v=>[v.duration,v.videoWidth,v.videoHeight])
  assert.deepEqual(clip,[18,1152,648])
  await screen(page,'explanation')
  await page.click('.source-note summary')
  const quote=await page.textContent('.source-note p')
  const first=(await state(page)).courses.find(c=>c.id==='sky').lessons[1].chapters[0]
  assert.ok([first.text,first.visual].some(s=>s.includes(quote.slice(1,-1))))
  await press(page,'Escape')
  await wait(page,'.feedback .result')
  await page.click('.pause-tools [data-topics]')
  await wait(page,'[data-explain]')
  assert.equal(await page.locator('[data-explain]').count(),2)
  await screen(page,'topics')
  step('Question and selection persisted across playback, seeking and transcript use. Rendered a working 18-second explanation')
  await page.click('[data-tab=map]')
  await page.locator('#stage').focus()
  await press(page,'End')
  await position(page,30)
  await page.click('.watch-top .back')
  await wait(page,'.all-lessons')
  const before=(await state(page)).courses.find(c=>c.id==='sky').lessons[1]
  assert.ok(before.seconds<16 && !before.watched,'seeking to end gave credit')
  await screen(page,'course')
  await page.click('[data-plan]')
  await page.click('[data-time="30"]')
  await page.click('[data-skip]')
  await wait(page,'.plan-panel .row-between span')
  assert.equal(await page.locator('.mini-map li').count(),1)
  assert.equal(await page.locator('.lesson-list li').count(),3)
  await page.click('[href="#explore"]')
  await wait(page,'.course-card')
  await page.click('.course-card[href="#course/weather"]')
  await wait(page,'[data-plan]')
  await page.click('[data-plan]')
  await screen(page,'time-check')
  await page.click('[data-time="60"]')
  // The check is rebuilt while it is open, so the page holds a question that is no longer the one
  // marked. Its answer is a choice number: nothing is marked, and the check starts again with
  // the reason said inside the dialog.
  let rebuilt=true
  await page.route('**/api/entry/weather',async route=>{
    if(!rebuilt)return route.continue()
    rebuilt=false
    const read=await route.fetch(), questions=await read.json()
    questions[0].stamp='0'.repeat(16)
    await route.fulfill({response:read,json:questions})
  })
  await page.click('[data-entry]')
  await wait(page,'[data-choice]')
  await page.click('[data-choice="1"]')
  await page.click('[data-advance]')
  await page.click('[data-pass]')
  const turnedDown=page.waitForResponse(r=>r.url().endsWith('/api/path'))
  await page.click('[data-pass]')
  assert.deepEqual([(await turnedDown).status(),(await (await turnedDown).json()).code],[409,'entry_changed'])
  assert.match(expected.pop(),/^409 .*\/api\/path$/)
  await wait(page,'#dialog [role=status]')
  assert.equal(await page.evaluate(async()=>document.querySelector('#dialog [role=status]').textContent===
    (await import('/assets/i18n.js')).t('error.code.entry_changed')),true)
  assert.equal(await page.locator('#dialog .track i').getAttribute('style'),`width:${100/3}%`)
  assert.equal(await page.locator('#dialog [data-choice][aria-pressed=true]').count(),0)
  const unmarked=await state(page)
  assert.equal(unmarked.courses.find(c=>c.id==='weather').enrolled,false)
  await screen(page,'entry-check-rebuilt')
  await page.unroute('**/api/entry/weather')
  step('An entry check rebuilt while open marks nothing and starts again')
  await page.click('[data-choice="1"]')
  await page.click('[data-advance]')
  await page.click('[data-prev]')
  assert.equal(await page.locator('[data-choice="1"]').getAttribute('aria-pressed'),'true')
  await page.click('[data-advance]')
  await page.click('[data-pass]')
  await page.click('[data-choice="2"]')
  await page.click('[data-advance]')
  await wait(page,'[data-done]')
  assert.equal(await page.locator('.results>div').count(),2)
  await page.click('[data-done]')
  await wait(page,'.row-between strong')
  await page.reload()
  await wait(page,'.row-between strong')
  const weather=(await state(page)).courses.find(c=>c.id==='weather')
  assert.equal(weather.budget,60)
  assert.equal(weather.enrolled,true)
  assert.ok(weather.lessons.filter(l=>weather.path.includes(l.id)).reduce((n,l)=>n+l.duration,0)<=60)
  await page.click('.avatar')
  await wait(page,'#preferences')
  await screen(page,'profile')
  await page.click('.review-list [href="#watch/phases/0"]')
  await movie(page)
  await playing(page)
  await press(page,'k')
  await paused(page)
  assert.ok(await time(page)<2,'profile opened the wrong timestamp')
  await press(page,'5')
  await position(page,15)
  await page.click('.pause-tools [data-quiz]')
  await wait(page,'.question')
  assert.match(await page.locator('.question-intro').textContent(),/Follow-up check/)
  assert.notEqual(await page.locator('.question').textContent(),prompt)
  await screen(page,'recheck')
  await page.click('[data-option="1"]')
  await page.click('[data-submit]')
  await wait(page,'.result.pass')
  assert.equal(await page.locator('.review-hint').count(),0)
  await page.click('.avatar')
  await wait(page,'#preferences')
  assert.equal(await page.locator('.review-list:not(.passed) [href="#watch/phases/0"]').count(),0)
  assert.equal(await page.locator('.review-list.passed [href="#watch/phases/0"]').count(),1)
  step('Focus remains on practice. A profile review opens the missed section and a different question clears it.')
  await page.fill('[name=name]','Sam <i>Test</i>')
  await page.locator('.chips label').filter({hasText:'Weather'}).click()
  await page.uncheck('[name=signals]')
  await page.click('#preferences [type=submit]')
  await page.waitForFunction(()=>document.querySelector('.avatar')?.innerText==='S')
  const s=await state(page)
  assert.equal(s.name,'Sam <i>Test</i>')
  assert.equal(s.signals,false)
  assert.ok(s.interests.includes('weather'))
  await page.click('[data-reset]')
  await page.click('[data-confirm]')
  await wait(page,'.feature')
  assert.equal((await state(page)).sample,false)
  assert.equal((await state(page)).signals,false)
  assert.equal((await state(page)).courses.filter(c=>c.enrolled).length,0)
  await screen(page,'empty')
  await page.click('[data-interests]')
  await page.locator('.chips label').filter({hasText:'Photography'}).click()
  await press(page,'Escape')
  assert.deepEqual((await state(page)).interests,[])
  await page.click('.feature a')
  await page.click('[href="#course/maps"]')
  await page.click('[data-enrol]')
  await movie(page)
  assert.ok(page.url().endsWith('#watch/scale'))
  step('Changing budgets, skipping entry, editing answers, viewing all lessons, reload, activity opt-out and fresh start')
}

async function newLearner(browser){
  const page=await pageFor(browser,390,844,true)
  try{
    await page.goto(local('#profile'))
    await page.tap('[data-reset]')
    await page.tap('[data-confirm]')
    await wait(page,'[data-interests]')
    await page.tap('[data-interests]')
    await page.locator('.chips label').filter({hasText:'Photography'}).tap()
    await screen(page,'first-interests')
    await page.tap('[data-save-interests]')
    await wait(page,'.starter [href="#course/camera"]')
    assert.equal(await page.locator('.starter h2').textContent(),'Better photographs')
    const otherCourses=(await state(page)).courses.filter(c=>c.id!=='camera')
    assert.deepEqual((await page.locator('.course-card').evaluateAll(cards=>cards.map(c=>c.getAttribute('href')))).sort(),
      otherCourses.map(c=>'#course/'+c.id).sort())
    assert.equal(await page.locator('.course-card[href="#course/camera"]').count(),0)
    await page.reload()
    await wait(page,'.starter [href="#course/camera"]')
    assert.ok(await page.locator('.starter .big-cover').evaluate(img=>
      img.offsetHeight===img.closest('.feature').clientHeight))
    await screen(page,'first-suggestion')
    await page.tap('[data-interests]')
    await page.locator('.chips label').filter({hasText:'Photography'}).tap()
    await page.tap('[data-save-interests]')
    await wait(page,'.starter [href="#explore"]')
    assert.deepEqual((await state(page)).interests,[])
    assert.equal((await state(page)).courses.filter(c=>c.enrolled).length,0)
    step('First visit supports browsing, opting into a subject, saving it and clearing it')
  }finally{await page.close()}
}

// Ravi is the Hindi sample learner: one switch changes the interface, the course text and the captions.
async function hindi(browser){
  for(const width of [1280,320]){
    const page=await pageFor(browser,width,844,width<800)
    try{
      await page.goto(base)
      await wait(page,'.feature')
      assert.equal(await page.getAttribute('html','lang'),'en')
      await page.click('[data-personas]')
      assert.equal(await page.getAttribute('[data-persona="asha"]','aria-checked'),'true')
      assert.equal(await page.getAttribute('#persona-menu [href="/teacher"]','role'),'menuitem')
      await page.click('[data-persona="ravi"]')
      await page.waitForFunction(()=>document.documentElement.lang==='hi')
      const s=await state(page)
      assert.deepEqual([s.persona,s.lang,s.name],['ravi','hi','Ravi'])
      assert.equal(await page.locator('h1').textContent(),'फिर से स्वागत है, Ravi')
      assert.equal(await page.textContent('nav a[href="#explore"]'),'सभी कोर्स')
      assert.equal(await page.getAttribute('[data-lang="hi"]','aria-pressed'),'true')
      assert.equal(await page.textContent('[data-lang="en"]'),'English')
      const weather=s.courses.find(c=>c.id==='weather')
      assert.match(weather.title,/[\u0900-\u097F]/)
      assert.equal(await page.textContent('.course-card[href="#course/weather"] h3'),weather.title)
      assert.equal(await page.evaluate(()=>document.fonts.check('500 16px "Noto Sans Devanagari"','क')),true)
      await screen(page,'hindi-dashboard-'+width)
      // A link to the second chapter: the lesson opens at its start.
      const clouds=weather.lessons.find(l=>l.id==='clouds')
      const from=clouds.chapters[1].start
      await page.goto(local('#watch/clouds/1'))
      await movie(page)
      await position(page,from)
      assert.equal(await page.locator('h1').textContent(),clouds.title)
      // One caption language at a time: the page's.
      assert.deepEqual(await page.locator('#film track').evaluateAll(ts=>ts.map(t=>[t.srclang,new URL(t.src).pathname])),[['hi','/media/clouds.hi.vtt']])
      assert.ok(await page.getAttribute('#film','poster'))
      // In Hindi the captions are on before the learner asks.
      assert.equal(await page.getAttribute('.ctrl-cc','aria-pressed'),'true')
      await page.locator('#film').evaluate((v,t)=>{v.currentTime=t},from+3)
      await position(page,from+3)
      await page.waitForFunction(()=>/[\u0900-\u097F]/.test(document.querySelector('.subtitles').textContent))
      await page.locator('#stage').focus()
      await press(page,'c')
      await page.locator('.subtitles').waitFor({state:'hidden'})
      await page.reload()
      await movie(page)
      assert.equal(await page.getAttribute('.ctrl-cc','aria-pressed'),'false','captions the learner turned off came back')
      await page.locator('#film').evaluate((v,t)=>{v.currentTime=t},from+3)
      await position(page,from+3)
      await page.waitForFunction(()=>!document.querySelector('#film').seeking)
      await page.click('.pause-tools [data-topics]')
      await page.click('button[data-explain="0"]')
      await wait(page,'.beats li')
      assert.deepEqual(await page.locator('.beats li b').allTextContents(),['ध्यान से देखें','यह क्यों होता है','खुद आज़माएँ'])
      assert.match(await page.textContent('.beats li span'),/[\u0900-\u097F]/)
      assert.equal(await page.locator('[data-clip]').count(),0,'the clip cannot draw Hindi')
      await screen(page,'hindi-explanation-'+width)
      assert.ok((await page.locator('.lang button').evaluateAll(list=>list.map(b=>b.getBoundingClientRect())
        .filter(r=>r.width))).every(r=>r.width>=44 && r.height>=44),'a language button is under 44 px')
      await page.click('[data-lang="en"]')
      await page.waitForFunction(()=>document.documentElement.lang==='en')
      await movie(page)
      // The address still names chapter 2, but the lesson stays where it was.
      assert.ok(page.url().endsWith('#watch/clouds/1'))
      await page.waitForFunction(()=>!document.querySelector('#film').seeking)
      assert.ok(Math.abs(await time(page)-(from+3))<.5,'switching language moved the lesson to '+await time(page))
      assert.equal((await state(page)).persona,'ravi')
      assert.deepEqual(await page.locator('#film track').evaluateAll(ts=>ts.map(t=>new URL(t.src).pathname)),['/media/clouds.vtt'])
      assert.equal(await page.locator('h1').textContent(),'How clouds form')
      // The menu shows each student's own language, not a fixed one: Ravi now reads English.
      await page.click('[data-personas]')
      await page.click('[data-persona="asha"]')
      await page.waitForFunction(()=>document.querySelector('.avatar')?.classList.contains('asha'))
      await page.click('[data-personas]')
      assert.deepEqual(await page.locator('#persona-menu [data-persona] small').allTextContents(),['English','English'])
      await press(page,'Escape')
      step('Ravi sees the interface, the course and one caption track in Hindi, and English again on request, at '+width+' px')
    }catch(err){await page.screenshot({path:path('hindi-failed-'+width),fullPage:true});throw err}
    finally{await page.close()}
  }
}

// A class scheduled by the teacher reaches the learner's dashboard, with its link marked as simulated.
async function liveClass(browser){
  const page=await pageFor(browser,1280,900)
  try{
    await page.goto(base)
    await wait(page,'.feature')
    assert.equal(await page.locator('.live-classes').count(),0)
    await page.evaluate(async code=>{
      const post=(path,body)=>fetch('/api/teacher/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(async r=>{
        if(!r.ok)throw Error(await r.text())
        return r.json()
      })
      await post('enter',{code})
      await post('sessions',{title:'Moon phases, live',course:'sky',start:'2031-03-04T17:30',minutes:45,provider:'zoom'})
      await post('sessions',{title:'Not for this learner',course:'weather',start:'2031-03-05T17:30',minutes:30,provider:'meet'})
      // Two classes that are over: one with a recording from a course Asha has not joined, one with none.
      const old=await post('sessions',{title:'Clouds, last term',course:'sky',start:'2020-03-04T17:30',minutes:30,provider:'meet'})
      await post('sessions/'+old.id+'/recording',{lesson:'clouds'})
      await post('sessions',{title:'Over, nothing recorded',course:'sky',start:'2020-03-05T17:30',minutes:30,provider:'teams'})
      await post('leave',{})
    },process.env.ORBIT_TEST_CODE)
    await page.reload()
    await wait(page,'.live-classes')
    const row=page.locator('.live-classes li')
    assert.deepEqual(await page.locator('.live-classes li b').allTextContents(),['Moon phases, live','Clouds, last term'])
    assert.equal(await page.locator('.live-classes h3').textContent(),'Recordings of past classes')
    const text=await row.first().innerText()
    for(const part of ['Moon phases, live','The night sky','Zoom','45 min','Simulated link','4 Mar','17:30'])assert.ok(text.includes(part),'missing '+part+' in '+text)
    assert.equal(await page.locator('.live-classes a[target]').count(),0,'a simulated link still opens a new tab')
    assert.equal(await row.nth(1).locator('[data-join]').count(),0,'a finished class offers Join')
    await screen(page,'live-class')
    await row.first().locator('[data-join]').click()
    await wait(page,'#dialog .join-url')
    const note=await page.locator('#dialog').innerText()
    for(const part of ['Moon phases, live','Zoom','45 min','17:30','Simulated link','No meeting account is connected'])assert.ok(note.includes(part),'missing '+part+' in '+note)
    assert.match(await page.textContent('.join-url'),/^https:\/\/zoom\.example\//)
    assert.equal(page.context().pages().length,1)
    await screen(page,'live-join')
    await page.click('#dialog .form-actions [data-close]')
    // A class on a connected account has a real meeting: Join is a plain link to it, with no label and no dialog.
    // The account is a stand-in on this machine (tests/provider_fake.py), and the page never calls it.
    const provider=mode=>fetch(process.env.ORBIT_FAKE_PROVIDER+'/control/'+mode,{method:'POST'})
    const staff=(method,path,body)=>page.evaluate(async([code,method,path,body])=>{
      const call=(method,path,body)=>fetch('/api/teacher/'+path,{method,headers:{'Content-Type':'application/json'},body:body&&JSON.stringify(body)}).then(async r=>{
        if(!r.ok)throw Error(await r.text())
        return r.json()
      })
      await call('POST','enter',{code})
      const answer=await call(method,path,body)
      await call('POST','leave',{})
      return answer
    },[process.env.ORBIT_TEST_CODE,method,path,body])
    await provider('on')
    const real=await staff('POST','sessions',{title:'Tides, live',course:'sky',start:'2031-03-03T10:00',minutes:40,provider:'zoom'})
    assert.equal(real.simulated,false)
    await page.reload()
    await wait(page,'.live-classes')
    assert.deepEqual(await page.locator('.live-classes li b').allTextContents(),['Tides, live','Moon phases, live','Clouds, last term'])
    const join=row.first().locator('a[target=_blank]')
    assert.equal(await join.getAttribute('href'),'https://us05web.zoom.us/j/85746065432?pwd=aBc.1')
    assert.equal(await join.getAttribute('rel'),'noopener')
    const top=await row.first().innerText()
    assert.ok(top.includes('Zoom') && top.includes('Join') && !top.includes('Simulated link'),top)
    assert.equal(await row.first().locator('[data-join]').count(),0,'a real meeting still explains itself in a dialog')
    assert.ok((await row.nth(1).innerText()).includes('Simulated link'),'the placeholder class lost its label')
    assert.equal(await page.locator('.live-classes a[target]').count(),1)
    await screen(page,'live-class-real')
    assert.equal((await staff('DELETE','sessions/'+real.id)).meeting,'removed')
    await provider('off')
    await page.reload()
    await wait(page,'.live-classes')
    assert.deepEqual(await page.locator('.live-classes li b').allTextContents(),['Moon phases, live','Clouds, last term'])
    // The recording is in a course she has not joined: it joins her and opens that lesson, not the course's first.
    assert.equal((await state(page)).courses.find(c=>c.id==='weather').enrolled,false)
    await row.nth(1).locator('[data-start="clouds"]').click()
    await movie(page)
    assert.ok(page.url().endsWith('#watch/clouds'),page.url())
    assert.equal(await page.locator('h1').textContent(),'How clouds form')
    assert.equal((await state(page)).courses.find(c=>c.id==='weather').enrolled,true)
    step('Classes to come offer Join, which explains the simulated link in place. Finished classes offer their recording, and it opens the exact lesson')
  }finally{await page.close()}
}

// A second tab switches student. The first tab's next change is refused, and it catches up.
async function otherTab(browser){
  const page=await pageFor(browser,1280,900)
  const post=(path,body)=>page.evaluate(([path,body])=>fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),[path,body])
  try{
    await page.goto(base)
    await wait(page,'[data-hide]')
    assert.equal(await page.locator('h1').textContent(),'Welcome back, Asha')
    const ravi=await post('persona',{id:'ravi'})
    assert.equal(expected.length,0)
    await page.locator('[data-hide]').first().click()
    await page.waitForFunction(()=>document.documentElement.lang==='hi')
    await wait(page,'[data-hide]')
    assert.match(await page.locator('h1').textContent(),/Ravi/)
    await page.waitForFunction(()=>/दूसरे टैब/.test(document.querySelector('#toast').textContent))
    assert.equal(expected.length,1)
    assert.match(expected[0],/^409 .*\/api\/suggestion$/)
    assert.deepEqual((await state(page)).hidden,ravi.hidden,'the refused change still landed')
    await page.locator('[data-hide]').first().click()
    await eventually(page,async()=>(await (await fetch('/api/state')).json()).hidden.length===1)
    assert.equal(expected.length,1)
    step('A change from a tab showing another student is refused, and the tab reloads as the current one')
    await page.goto(local('#profile'))
    await page.click('[data-reset]')
    await page.click('[data-confirm]')
    await wait(page,'.feature')
    let s=await state(page)
    assert.deepEqual([s.persona,s.sample,s.personas.find(p=>p.id==='ravi').sample],['',false,false])
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await screen(page,'restore-samples')
    await page.click('#dialog [data-confirm]')
    await page.waitForFunction(()=>/Ravi/.test(document.querySelector('h1')?.textContent))
    s=await state(page)
    assert.deepEqual([s.persona,s.sample,s.name,s.lang],['ravi',true,'Ravi','hi'])
    assert.ok(s.courses.some(c=>c.enrolled))
    assert.ok(s.personas.every(p=>p.sample))
    step('Start fresh on a sample student can be undone from the student menu')
    // Another tab saves something while the restore is on its way. The restore is refused whole:
    // nothing is restored and the save is still there.
    let release
    const held=new Promise(done=>{release=done})
    await page.route('**/api/persona',async route=>{await held;await route.continue()})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    const asked=page.waitForRequest(r=>r.url().endsWith('/api/persona'))
    const answered=page.waitForResponse(r=>r.url().endsWith('/api/persona'))
    await page.click('#dialog [data-confirm]')
    assert.deepEqual(Object.keys((await asked).postDataJSON().was).sort(),['asha','ravi'])
    await page.evaluate(async()=>{
      const shown=(await (await fetch('/api/state')).json()).shown
      const r=await fetch('/api/profile',{method:'POST',headers:{'Content-Type':'application/json','X-Orbit-Shown':shown},
        body:JSON.stringify({name:'Just saved',signals:true,interests:[]})})
      if(!r.ok)throw Error('profile '+r.status)
    })
    release()
    assert.equal((await answered).status(),409)
    await page.unroute('**/api/persona')
    s=await state(page)
    assert.deepEqual([s.persona,s.name],['ravi','Just saved'])
    await restore(page,'ravi')
    assert.equal((await state(page)).name,'Ravi')
    step('A save made in another tab while samples are being restored refuses the restore and is kept')
    // The dialog reads what it will replace before it can be confirmed.
    await page.reload()   // the restore just above was made outside the page
    await wait(page,'[data-personas]')
    const confirm=page.locator('#dialog [data-confirm]')
    let read
    const reading=new Promise(done=>{read=done})
    await page.route('**/api/state',async route=>{await reading;await route.continue()})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await wait(page,'#dialog [data-confirm]')
    assert.deepEqual([await confirm.isDisabled(),await confirm.getAttribute('aria-busy')],[true,'true'])
    read()
    await page.waitForFunction(()=>!document.querySelector('#dialog [data-confirm]').disabled)
    await page.unroute('**/api/state')
    assert.equal(await confirm.getAttribute('aria-busy'),null)
    // Saved in another tab after that read and before the click: Confirm sends what was read, so
    // the restore is refused, the save is kept and the learner is asked again.
    await otherSave(page,'Saved before the click')
    const refusal=page.waitForResponse(r=>r.url().endsWith('/api/persona'))
    await confirm.click()
    const refused=await refusal
    assert.deepEqual([refused.status(),(await refused.json()).code],[409,'samples_changed'])
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    await eventually(page,async()=>document.querySelector('#toast').textContent===
      (await import('/assets/i18n.js')).t('error.code.samples_changed'))
    s=await state(page)
    assert.deepEqual([s.persona,s.name],['ravi','Saved before the click'])
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await confirm.click()
    await eventually(page,async()=>(await (await fetch('/api/state')).json()).name==='Ravi')
    step('Restore reads what it replaces before Confirm works. A later save refuses it and asks again')
    // The read fails. Confirm stays off and stops saying it is busy, and the reason and a way to
    // try again are inside the dialog. Closing it puts focus back on the menu button.
    let down=true
    await page.route('**/api/state',route=>down?route.fulfill({status:503,json:{}}):route.continue())
    provoked.add('503 /api/state')
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await wait(page,'#dialog [data-problem]')
    assert.deepEqual([await confirm.isDisabled(),await confirm.getAttribute('aria-busy')],[true,null])
    assert.equal(await page.evaluate(async()=>document.querySelector('#dialog [data-problem] p').textContent===
      (await import('/assets/i18n.js')).t('samples.readError')),true)
    await screen(page,'restore-read-failed')
    down=false
    await page.click('#dialog [data-again]')
    await page.waitForFunction(()=>!document.querySelector('#dialog [data-confirm]').disabled)
    assert.deepEqual([await page.locator('#dialog [data-problem]').isHidden(),await confirm.getAttribute('aria-busy')],[true,null])
    await page.unroute('**/api/state')
    await press(page,'Escape')
    await page.waitForFunction(()=>document.activeElement?.matches('[data-personas]'))
    assert.equal((await state(page)).name,'Ravi')
    step('A failed read is said inside the restore dialog and can be tried again. Closing returns focus to the menu button')
    // Both students started fresh: the restore still ends on the one on screen.
    for(const id of ['asha','ravi']){
      if((await state(page)).personas.find(p=>p.here).id!==id){
        await page.click('[data-personas]')
        await page.click(`[data-persona="${id}"]`)
        await eventually(page,async id=>(await (await fetch('/api/state')).json()).personas.find(p=>p.here).id===id,id)
      }
      await page.goto(local('#profile'))
      await page.click('[data-reset]')
      await page.click('[data-confirm]')
      await wait(page,'.feature')
    }
    s=await state(page)
    assert.deepEqual([s.persona,s.personas.map(p=>p.sample),s.personas.find(p=>p.here).id],['',[false,false],'ravi'])
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await confirm.click()
    await page.waitForFunction(()=>/Ravi/.test(document.querySelector('h1')?.textContent))
    s=await state(page)
    assert.deepEqual([s.persona,s.name,s.personas.map(p=>p.sample)],['ravi','Ravi',[true,true]])
    step('With both students started fresh, restore ends on the one on screen')
  }finally{await page.close()}
}

// A change another tab of this browser saves for the student on screen.
const otherSave=(page,name)=>page.evaluate(async name=>{
  const shown=(await (await fetch('/api/state')).json()).shown
  const r=await fetch('/api/profile',{method:'POST',headers:{'Content-Type':'application/json','X-Orbit-Shown':shown},
    body:JSON.stringify({name,signals:true,interests:[]})})
  if(!r.ok)throw Error('profile '+r.status)
},name)

async function restoreOverFilm(browser){
  // Its own browser profile, so that a second tab can share the cookie.
  const tabs=await browser.newContext({viewport:{width:1280,height:900},reducedMotion:'reduce'})
  const page=watch(await tabs.newPage())
  page.setDefaultTimeout(patience||6000)
  page.on('pageerror',err=>errors.push(err.message))
  const saves=[]
  page.on('request',r=>{if(r.url().endsWith('/api/view')||r.url().endsWith('/api/state'))saves.push(r.url().split('/').at(-1))})
  try{
    await page.goto(local('#watch/phases'))
    await movie(page)
    await position(page,13)
    await press(page,'ArrowRight')
    await position(page,18)
    await page.waitForFunction(()=>!document.querySelector('#film').seeking)
    await settled(page)
    // The film's last save goes first. Until it is answered and the page has read what is saved,
    // there is nothing to confirm.
    let letGo
    const held=new Promise(done=>{letGo=done})
    await page.route('**/api/view',async route=>{await held;await route.continue()})
    saves.length=0
    await page.click('[data-personas]')
    const lastSave=page.waitForRequest(r=>r.url().endsWith('/api/view'))
    await page.click('[data-restore-samples]')
    const confirm=page.locator('#dialog [data-confirm]')
    await wait(page,'#dialog [data-confirm]')
    await lastSave
    assert.equal(await confirm.isDisabled(),true)
    assert.deepEqual(saves,['view'])
    letGo()
    await page.waitForFunction(()=>!document.querySelector('#dialog [data-confirm]').disabled)
    await page.unroute('**/api/view')
    assert.deepEqual(saves,['view','state'])
    // Cancel: nothing is restored and the film is back where it was, ready to play on.
    await page.click('#dialog .button[data-close]')
    await movie(page)
    await position(page,18)
    let s=await state(page)
    assert.deepEqual(s.personas.map(p=>p.sample),[true,true])
    await page.locator('#film').evaluate(v=>v.play())
    await page.waitForFunction(()=>document.querySelector('#film').currentTime>19.6)
    await page.locator('#film').evaluate(v=>v.pause())
    await eventually(page,async()=>(await (await fetch('/api/state')).json()).courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position>19.5)
    step('Cancelling the restore dialog leaves the film where it was, and it plays on and saves')
    // Closed with Escape while the film's last save is still on its way: the film saves again afterwards.
    const watched=()=>state(page).then(s=>s.courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position)
    await settled(page)
    let free
    const stuck=new Promise(done=>{free=done})
    await page.route('**/api/view',async route=>{await stuck;await route.continue()})
    await page.click('[data-personas]')
    const waitingSave=page.waitForRequest(r=>r.url().endsWith('/api/view'))
    await page.click('[data-restore-samples]')
    await waitingSave
    await press(page,'Escape')
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    free()
    await settled(page)
    await page.unroute('**/api/view')
    const reached=await watched()
    await page.locator('#film').evaluate(v=>v.play())
    await page.waitForFunction(t=>document.querySelector('#film').currentTime>t+1.6,reached)
    await page.locator('#film').evaluate(v=>v.pause())
    await eventually(page,async t=>(await (await fetch('/api/state')).json()).courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position>t+1.5,reached)
    step('Closing the dialog with Escape while the last save is on its way leaves the film saving as before')
    // With the film open again: a save from another tab after the dialog has read refuses the
    // restore. The save is kept and the film comes back. Asked again, the restore goes through.
    await settled(page)
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await page.waitForFunction(()=>!document.querySelector('#dialog [data-confirm]').disabled)
    await otherSave(page,'Saved while the dialog was open')
    const refusal=page.waitForResponse(r=>r.url().endsWith('/api/persona'))
    await confirm.click()
    assert.equal((await refusal).status(),409)
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    await movie(page)
    s=await state(page)
    assert.equal(s.name,'Saved while the dialog was open')
    assert.ok(s.courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position>19.5)
    step('With a film open, a save from another tab after the dialog read refuses the restore and is kept')
    // A dialog closed before its read came back does not end the hold of the dialog opened after it.
    await settled(page)
    let late, armed=false, parkedRead, delivered
    const lateRead=new Promise(done=>{late=done})
    const firstAsked=new Promise(done=>{parkedRead=done})
    const lateAnswered=new Promise(done=>{delivered=done})
    await page.route('**/api/state',async route=>{
      if(!armed)return route.continue()
      armed=false
      parkedRead()
      await lateRead
      await route.fulfill({response:await route.fetch()})
      delivered()
    })
    await page.click('[data-personas]')
    armed=true                                    // the first dialog's read, and no other, is kept back
    await page.click('[data-restore-samples]')
    await firstAsked
    await press(page,'Escape')
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await page.waitForFunction(()=>!document.querySelector('#dialog [data-confirm]').disabled)
    late()
    await lateAnswered
    await page.waitForTimeout(400)                // the first dialog has had its answer and tidied up
    await page.unroute('**/api/state')
    assert.equal(await page.locator('#stage').evaluate(stage=>stage.inert),true)
    await page.click('#dialog .button[data-close]')
    await page.waitForFunction(()=>!document.querySelector('#stage').inert)
    step('A restore dialog closed before its read came back cannot end the hold of the one opened after it')
    // Confirmed: until the answer is back the dialog stays up whatever is pressed, so the page
    // behind it is out of reach. The film plays nothing and saves nothing, and a move to another
    // page waits. So nothing watched can be lost if the restore is refused, and nothing this
    // page does can refuse it.
    await settled(page)
    const seenSoFar=await watched()
    let pass
    const parked=new Promise(done=>{pass=done})
    await page.route('**/api/persona',async route=>{await parked;await route.continue()})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    const dispatched=page.waitForRequest(r=>r.url().endsWith('/api/persona'))
    await confirm.click()
    await dispatched
    saves.length=0
    const stoodAt=await time(page)
    const still=()=>page.evaluate(()=>[document.querySelector('#dialog').open,document.querySelector('#film').paused,document.querySelector('#film').currentTime])
    for(const key of ['Escape','Escape','k'])await press(page,key)   // twice: a second Escape closes a dialog that refused the first
    await page.waitForTimeout(400)
    assert.deepEqual(await still(),[true,true,stoodAt])
    await page.click('#dialog .button[data-close]')
    await page.mouse.click(4,4)                                      // the backdrop
    await page.waitForTimeout(400)
    assert.deepEqual(await still(),[true,true,stoodAt])
    await page.evaluate(()=>{location.hash='#profile'})
    await page.waitForTimeout(400)
    assert.deepEqual([await page.locator('#film').count(),saves.filter(x=>x==='view')],[1,[]])
    await otherSave(page,'Saved while the restore waited')
    const turnedDown=page.waitForResponse(r=>r.url().endsWith('/api/persona'))
    pass()
    assert.equal((await turnedDown).status(),409)
    await page.unroute('**/api/persona')
    // Refused: the page goes where it was asked to, and what was saved before is all still there.
    await page.waitForFunction(()=>!document.querySelector('#film') && document.querySelector('[data-reset]'))
    s=await state(page)
    assert.deepEqual([s.name,s.courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position,saves.filter(x=>x==='view')],
      ['Saved while the restore waited',seenSoFar,[]])
    // Back on the film, it plays and saves as before.
    await page.evaluate(()=>{location.hash='#watch/phases'})
    await movie(page)
    await page.locator('#film').evaluate(v=>v.play())
    await page.waitForFunction(t=>document.querySelector('#film').currentTime>t+1.6,seenSoFar)
    await page.locator('#film').evaluate(v=>v.pause())
    await eventually(page,async t=>(await (await fetch('/api/state')).json()).courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position>t+1.5,seenSoFar)
    step('While a confirmed restore waits, its dialog stays, the film plays and saves nothing and a page move waits. Refused, nothing is lost')
    // Asked again in this one tab, the learner confirms and goes to the profile by the address
    // before the answer is back. Nothing this page does refuses the restore: it goes through,
    // and the film behind it saves nothing over the restored student.
    await settled(page)
    let go
    const waiting=new Promise(done=>{go=done})
    await page.route('**/api/persona',async route=>{await waiting;await route.continue()})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    const sent=page.waitForRequest(r=>r.url().endsWith('/api/persona'))
    await confirm.click()
    await sent
    // A play forced past the controls is stopped at once, long before the film could end.
    const from=await time(page)
    await page.locator('#film').evaluate(v=>v.play().catch(()=>{}))
    await page.waitForTimeout(600)
    assert.deepEqual(await page.locator('#film').evaluate((v,from)=>[v.paused,v.ended,v.currentTime-from<.3],from),[true,false,true])
    saves.length=0
    await page.evaluate(()=>{location.hash='#profile'})
    await page.waitForTimeout(400)
    const through=page.waitForResponse(r=>r.url().endsWith('/api/persona'))
    go()
    assert.equal((await through).status(),200)
    await page.waitForFunction(()=>/Welcome back, Asha/.test(document.querySelector('h1')?.textContent))
    await page.unroute('**/api/persona')
    await settled(page)
    s=await state(page)
    assert.deepEqual([s.name,s.courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position,saves.filter(x=>x==='view')],['Asha',13,[]])
    step('A restore confirmed in one tab goes through while a page move waits, and the film saves nothing over it')
    // The answer is lost on its way back. The restore happened, so the page must not go on as
    // the student it was showing: it reads what is saved and draws that, and the film plays and
    // saves as the restored student.
    const unknown=()=>eventually(page,async()=>document.querySelector('#toast').textContent===
      (await import('/assets/i18n.js')).t('samples.unknown'))
    const playOn=async()=>{
      await movie(page)
      const at=await watched()
      await page.locator('#film').evaluate(v=>v.play())
      await page.waitForFunction(t=>document.querySelector('#film').currentTime>t+1.6,at)
      await page.locator('#film').evaluate(v=>v.pause())
      await eventually(page,async t=>(await (await fetch('/api/state')).json()).courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position>t+1.5,at)
    }
    await page.evaluate(()=>{location.hash='#watch/phases'})
    await movie(page)
    await settled(page)
    await otherSave(page,'Before the lost answer')
    await page.route('**/api/persona',async route=>{
      await route.fetch()                                           // the server restores
      await route.fulfill({status:503,json:{error:'Temporarily unavailable'}})
    },{times:1})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await confirm.click()
    await unknown()
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    s=await state(page)
    assert.deepEqual([s.name,s.courses.flatMap(c=>c.lessons).find(l=>l.id==='phases').position],['Asha',13])
    await playOn()
    step('A restore that happened but whose answer was lost is read from what is saved, and the film plays on as the restored student')
    // The request is lost before it arrives. The page reads that nothing was restored and marks
    // the record, so the lost request is refused if it still arrives. The film plays and saves.
    await settled(page)
    await otherSave(page,'Kept through a lost request')
    let lost
    await page.route('**/api/persona',async route=>{
      lost={body:route.request().postData(),shown:route.request().headers()['x-orbit-shown']}
      await route.abort()
    },{times:1})
    await page.click('[data-personas]')
    await page.click('[data-restore-samples]')
    await confirm.click()
    await unknown()
    await page.waitForFunction(()=>!document.querySelector('#dialog').open)
    await movie(page)
    assert.equal(await page.evaluate(async lost=>(await fetch('/api/persona',{method:'POST',
      headers:{'Content-Type':'application/json','X-Orbit-Shown':lost.shown},body:lost.body})).status,lost),409)
    assert.equal((await state(page)).name,'Kept through a lost request')
    await playOn()
    step('A restore lost before it arrived cannot land later, and the film plays and saves on')
    // The ninth audit. Eclipse opens at 0:00, so nothing is saved by a seek before play: what
    // is watched next is saved only if the page is on the record the server now has.
    const lesson=async(id,from=page)=>(await state(from)).courses.flatMap(c=>c.lessons).find(l=>l.id===id)
    const view=async(id,from=page)=>{
      // Plays 1.6 s with the keyboard, as a learner does. Says how much more the server then holds.
      await movie(from)
      const before=(await lesson(id,from)).seconds, at=await time(from)
      await press(from,'k')
      await from.waitForFunction(t=>document.querySelector('#film')?.currentTime>t+1.6,at)
      await press(from,'k')
      await paused(from)
      await eventually(from,async([id,before])=>(await (await fetch('/api/state')).json()).courses
        .flatMap(c=>c.lessons).find(l=>l.id===id).seconds>before+1.5,[id,before])
    }
    const eclipse=async()=>{
      await page.evaluate(()=>{location.hash='#watch/eclipse'})
      await page.waitForFunction(()=>/shadows/.test(document.querySelector('h1')?.textContent))
      await movie(page)
      await settled(page)
    }
    const ask=async()=>{
      await page.click('[data-personas]')
      await page.click('[data-restore-samples]')
      await confirm.click()
    }
    const down=route=>route.fulfill({status:503,contentType:'text/html',body:'<h1>503</h1>'})
    // Restores with nothing in the way, so that no film has a saved place: a page left
    // holding the record from before then opens a film at 0:00, with no seek to save.
    const afresh=async()=>{
      await ask()
      await page.waitForFunction(()=>location.hash==='#today' && /Welcome back, Asha/.test(document.querySelector('h1')?.textContent))
      await settled(page)
    }
    // The restore request a step kept back, sent as it was.
    const replay=()=>page.evaluate(async lost=>(await fetch('/api/persona',{method:'POST',
      headers:{'Content-Type':'application/json','X-Orbit-Shown':lost.shown},body:lost.body})).status,lost)
    for(const nth of [1,2]){
      // The restore happens and its answer is lost. Then one read of what is saved fails: the
      // first, or the one after it. "Try again" must read again before any film opens.
      await eclipse()
      await otherSave(page,'Before a failed read')
      let reads=0, armed=false
      await page.route('**/api/state',route=>armed && ++reads===nth?down(route):route.continue())
      await page.route('**/api/persona',async route=>{await route.fetch();armed=true;await down(route)},{times:1})
      await ask()
      if(nth===1){
        await wait(page,'[data-retry]')
        assert.equal(await page.locator('#film').count(),0)
        await page.click('[data-retry]')
      }
      await unknown()
      await page.unroute('**/api/state')
      assert.deepEqual([(await state(page)).name,(await lesson('eclipse')).seconds],['Asha',0])
      await view('eclipse')
    }
    step('After a lost answer and a failed read, Try again reads what is saved before the film opens, and what is watched next is kept')
    for(const nth of [1,2]){
      // The answer is lost and a read of what is saved is slow: the first, or the one after it.
      // The learner goes Back to another film meanwhile. That film must open on what is read.
      await afresh()
      await eclipse()
      await page.evaluate(()=>{location.hash='#watch/phases'})
      await page.waitForFunction(()=>/Moon/.test(document.querySelector('h1')?.textContent))
      await movie(page)
      await settled(page)
      let reads=0, armed=false, letRead, slow
      const held=new Promise(done=>{letRead=done}), holding=new Promise(done=>{slow=done})
      await page.route('**/api/state',async route=>{
        if(armed && ++reads===nth){slow();await held}
        await route.continue().catch(()=>{})
      })
      await page.route('**/api/persona',async route=>{await route.fetch();armed=true;await down(route)},{times:1})
      await ask()
      await Promise.race([holding,page.waitForTimeout(1000)])
      await page.goBack()
      await page.waitForTimeout(300)
      letRead()
      await page.waitForFunction(()=>/shadows/.test(document.querySelector('h1')?.textContent))
      await page.unroute('**/api/state')
      await movie(page)
      await settled(page)
      assert.deepEqual([(await state(page)).name,(await lesson('eclipse')).seconds],['Asha',0])
      await view('eclipse')
    }
    step('A move to another film while a lost answer is being settled waits for it, and that film opens on what is saved')
    // A reply that says it worked but is cut short is no answer. Taken for one, the page would
    // skip the mark, and the restore still on its way would land under the film.
    await eclipse()
    await otherSave(page,'Kept through a cut reply')
    let cut=false
    await page.route('**/api/state',route=>cut?(cut=false,route.fulfill({status:200,contentType:'application/json',body:'{"shown":"0123456789abcdef","cour'})):route.continue())
    await page.route('**/api/persona',async route=>{
      lost={body:route.request().postData(),shown:route.request().headers()['x-orbit-shown']}
      cut=true
      await route.abort()
    },{times:1})
    await ask()
    await wait(page,'[data-retry]')
    const marked=page.waitForResponse(r=>r.url().endsWith('/api/mark'))
    await page.click('[data-retry]')
    assert.equal((await marked).status(),200)
    await unknown()
    await page.unroute('**/api/state')
    await movie(page)
    await press(page,'k')
    await playing(page)
    assert.equal(await replay(),409)
    await press(page,'k')
    await paused(page)
    assert.equal((await state(page)).name,'Kept through a cut reply')
    await view('eclipse')
    step('A reply cut short is not taken for what is saved: the page asks again, marks the record, and the late restore is refused')
    // An error worded by something in between is not Orbit's refusal. The restore happened.
    await eclipse()
    await page.route('**/api/persona',async route=>{
      await route.fetch()
      await route.fulfill({status:503,json:{error:'Service unavailable',code:'unavailable'}})
    },{times:1})
    await ask()
    await unknown()
    assert.deepEqual([(await state(page)).name,(await lesson('eclipse')).seconds],['Asha',0])
    await view('eclipse')
    step('An error with a code Orbit does not use is not taken for a refusal: the page reads what is saved')
    // The page is loaded again while its restore is still on its way, so the new page knows
    // nothing of it. The film saves the moment it starts. The restore then names an older
    // record and is refused when it arrives, and what is watched is kept.
    await afresh()
    await eclipse()
    let drop
    const dropped=new Promise(done=>{drop=done})
    const asked=new Promise(done=>page.route('**/api/persona',async route=>{
      lost={body:route.request().postData(),shown:route.request().headers()['x-orbit-shown']}
      done()
      await dropped
      await route.abort().catch(()=>{})
    },{times:1}))
    await ask()
    await asked
    await page.reload()
    drop()
    await movie(page)
    assert.deepEqual([(await lesson('eclipse')).seconds,await time(page)],[0,0])
    const first=page.waitForResponse(r=>r.url().endsWith('/api/view'),{timeout:3000})
    await press(page,'k')
    assert.equal((await first).status(),200)
    assert.equal(await replay(),409)
    await page.waitForFunction(()=>document.querySelector('#film').currentTime>1.6)
    await press(page,'k')
    await paused(page)
    await eventually(page,async()=>(await (await fetch('/api/state')).json()).courses
      .flatMap(c=>c.lessons).find(l=>l.id==='eclipse').seconds>1.5)
    step('A film started on a page loaded again saves at once, so a restore still on its way is refused and what is watched is kept')
    // The mark that settles a lost restore is answered late. Meanwhile another tab moves the
    // browser to Ravi and plays. The late answer must leave the browser on Ravi.
    await eclipse()
    let letMark, sawMark
    const markHeld=new Promise(done=>{letMark=done}), markSent=new Promise(done=>{sawMark=done})
    let restoreSent=false
    await page.route(/\/api\/(mark|persona)$/,async route=>{
      if(!restoreSent){restoreSent=true;return route.abort()}
      const response=await route.fetch()
      sawMark()
      await markHeld
      await route.fulfill({response}).catch(()=>{})
    })
    await ask()
    await markSent
    const second=watch(await tabs.newPage())
    second.setDefaultTimeout(patience||6000)
    try{
      await second.goto(base)
      await second.click('[data-personas]')
      await second.click('[data-persona="ravi"]')
      await second.waitForFunction(()=>/Ravi/.test(document.querySelector('h1')?.textContent))
      await second.evaluate(()=>{location.hash='#watch/rain'})
      await movie(second)
      const before=(await lesson('rain',second)).seconds, at=await time(second)
      await press(second,'k')
      await second.waitForFunction(t=>document.querySelector('#film')?.currentTime>t+.8,at)
      letMark()
      await second.waitForFunction(t=>document.querySelector('#film')?.currentTime>t+1.6,at)
      await press(second,'k')
      await paused(second)
      await eventually(second,async before=>{
        const s=await (await fetch('/api/state')).json()
        return s.persona==='ravi' && s.courses.flatMap(c=>c.lessons).find(l=>l.id==='rain').seconds>before+1.5
      },before)
    }finally{await second.close()}
    await page.unroute(/\/api\/(mark|persona)$/)
    step('A late answer to the mark leaves the browser on the student another tab chose, and that tab keeps what it watched')
  }finally{await tabs.close()}
}

async function recovery(browser){
  const page=watch(await browser.newPage({viewport:{width:1280,height:900},reducedMotion:'reduce'}))
  page.setDefaultTimeout(patience||6000)
  const requests=[]
  page.on('response',r=>{if(r.url().endsWith('/api/view'))requests.push(r.status())})
  page.on('pageerror',err=>errors.push(err.message))
  try{
    await page.goto(local('#watch/phases'))
    await movie(page)
    await position(page,13)
    await press(page,'ArrowRight')
    await position(page,18)
    await page.waitForFunction(()=>!document.querySelector('#film').seeking)
    await page.locator('#film').evaluate(v=>v.dispatchEvent(new Event('error')))
    await page.click('[data-action=reload]')
    await movie(page)
    await position(page,18)
    await settled(page)
    await page.context().clearCookies()
    await press(page,'ArrowLeft')
    await wait(page,'.save-error')
    assert.match(await page.textContent('.save-error'),/Refresh this page/)
    await press(page,'ArrowRight')
    await position(page,18)
    await page.waitForFunction(()=>!document.querySelector('#film').seeking)
    await settled(page)
    assert.equal(requests.filter(x=>x===400).length,1)
    step('Media retry restores position. A lost session explains how to recover and stops automatic saves.')
  }finally{await page.close()}
}

async function unavailableExtras(browser){
  const page=watch(await pageFor(browser,1280,900))
  try{
    // Expose the optional controls on the real offline server. All fresh
    // requests must return its ungraded, prepared fallback with no API calls.
    let release
    const waitForCancel=new Promise(resolve=>{release=resolve})
    let extras=0
    await page.route('**/api/study',async route=>{
      const fresh=route.request().postDataJSON().fresh
      if(fresh && ++extras===1)await waitForCancel
      const response=await route.fetch()
      const item=await response.json()
      if(!fresh)item.canCreate=true
      await route.fulfill({response,json:item})
    })
    await page.goto(local('#watch/phases'))
    await movie(page)
    await position(page,13)
    await page.click('.pause-tools [data-quiz]')
    await page.click('[data-option="0"]')
    await page.click('[data-submit]')
    await wait(page,'[data-prepared]')
    const original=await page.textContent('.feedback .result')
    const before=await state(page)
    const sent=page.waitForRequest(req=>req.url().endsWith('/api/study')&&req.postDataJSON().fresh)
    await page.click('[data-another]')
    await sent
    await page.click('[data-cancel-extra]')
    // The cancelled request's own answer, then whatever the page does with it.
    const late=page.waitForResponse(r=>r.url().endsWith('/api/study')&&r.request().postDataJSON().fresh)
    release()
    await late
    await settled(page)
    assert.equal(await page.textContent('.feedback .result'),original)
    assert.ok(await page.locator('[data-another]').evaluate(b=>b===document.activeElement))
    await page.click('[data-another]')
    await wait(page,'.feedback [role=status]')
    assert.equal(await page.textContent('.feedback .result'),original)
    assert.equal(await page.locator('[data-another],[data-submit]').count(),0)
    await wait(page,'[data-prepared]')
    await screen(page,'extra-unavailable')
    await page.click('.feedback [data-explain]')
    await page.click('.explanation-dialog [data-more]')
    await wait(page,'.explanation-dialog [role=status]')
    await page.click('[data-clip]')
    await page.waitForFunction(()=>document.querySelector('video.explanation')?.readyState>=2)
    await screen(page,'extra-replay-unavailable')
    const after=await state(page)
    assert.equal(extras,3)
    assert.deepEqual(after.courses[0].lessons[1].checks,before.courses[0].lessons[1].checks)
    step('Unconfirmed extras preserve the result, the alternate question and the guided replay')
  }finally{await page.close()}
}

async function mobile(browser){
  for(const width of [320,390,768,1024]){
    const page=await pageFor(browser,width,844,true)
    try{
      await page.goto(base)
      await wait(page,'.feature')
      assert.equal((await state(page)).name,'Asha')
      await screen(page,'home-'+width,width===390)
      await page.goto(local('#watch/phases'))
      await movie(page)
      await position(page,13)
      const rect=await page.locator('#stage').boundingBox()
      const x=rect.x+rect.width*.8, y=rect.y+rect.height*.47
      await page.touchscreen.tap(x,y)
      await page.touchscreen.tap(x,y)
      await position(page,23)
      await page.tap('.peek-button')
      await wait(page,'#peek-details')
      await page.tap('.peek-button')
      await page.tap('.pause-tools [data-quiz]')
      await wait(page,'[data-option]')
      await screen(page,'mobile-quiz-'+width,width===390)
      await page.tap('[data-option="0"]')
      await page.tap('[data-submit]')
      await wait(page,'.result')
      await page.tap('[data-tab=transcript]')
      await screen(page,'transcript-'+width,width===390)
      await page.goto(local('#course/sky'))
      await wait(page,'.all-lessons')
      await page.tap('[data-plan]')
      await screen(page,'plan-'+width,false)
      await page.tap('[data-skip]')
      await page.waitForFunction(()=>!document.querySelector('dialog').open)
      if(width===320){
        // The longest name the profile accepts, with no space to break at.
        await page.evaluate(()=>fetch('/api/profile',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({name:'W'.repeat(36),interests:[],signals:true})}))
        await page.goto(base)
        await page.reload()
        await wait(page,'.course-card')
        await screen(page,'long-name-320',false)
        assert.ok(await page.locator('.course-card,.card-info,.card-next,.welcome h1').evaluateAll(list=>
          list.every(node=>node.getBoundingClientRect().right<=innerWidth+1)),'a card or the greeting is cut off at 320')
        assert.ok(await page.locator('.lang button').evaluateAll(list=>list.map(b=>b.getBoundingClientRect())
          .filter(r=>r.width).every(r=>r.width>=44 && r.height>=44)),'a language button is under 44 px')
      }
      step('Touch, two taps, isolated records and responsive layout at '+width+' px')
    }catch(err){await page.screenshot({path:path('mobile-failed-'+width),fullPage:true});throw err}
    finally{await page.close()}
  }
}


async function personalised(browser,width){
  const mobile=width<800
  const p=await pageFor(browser,width,mobile?844:960,mobile)
  const clock=secs=>fs.writeFileSync(process.env.ORBIT_TEST_CLOCK,String(secs))
  try {
    await p.goto(base)
    await wait(p,'.feature')
    const previous=await state(p)
    const first=previous.picks[0]
    await p.click(`[data-hide="${first}"]`)
    await wait(p,'#toast button')
    assert.deepEqual((await state(p)).hidden,[first])
    await p.click('#toast button')
    await wait(p,`[data-hide="${first}"]`)
    assert.deepEqual((await state(p)).picks,previous.picks)
    await p.click(`[data-hide="${first}"]`)
    await wait(p,'.manage-hidden')
    await p.click('nav a[href="#explore"]')
    await wait(p,`.course-card[href="#course/${first}"]`)
    await p.click('.avatar')
    await wait(p,'[data-restore]')
    await p.fill('input[name=name]','Rin')
    await p.click('[data-restore]')
    await p.waitForFunction(()=>!document.querySelector('[data-restore]'))
    assert.equal(await p.inputValue('input[name=name]'),'Rin')
    assert.equal((await state(p)).name,'Asha')
    await p.click('[data-search]')
    await p.fill('.search-input input','Why do photos blur?')
    await wait(p,'.search-status')
    await p.waitForFunction(()=>!document.querySelector('.search-status')?.textContent.startsWith('Looking for'))
    if(await p.locator('[data-moment]').count()){
      await checkSearchLines(p)
      await screen(p,'search-moment-'+width)
      await p.click('[data-moment="shutter"][data-topic="1"]')
      assert.equal((await state(p)).courses.find(c=>c.id==='camera').enrolled,false)
      await p.click('[data-results]')
      await p.click('[data-moment="shutter"][data-topic="1"]')
      await p.click('[data-add-moment]')
      await movie(p)
      await playing(p)
      await p.evaluate(()=>document.querySelector('#film').pause())
      const playedFromJump=await time(p)-9
      assert.ok(playedFromJump>=-.01 && playedFromJump<2)
      // Autoplay can save real playback between the seek landing and the pause.
      // The nine seconds skipped must never be credited.
      const credit=(await state(p)).courses.find(c=>c.id==='camera').lessons[0].seconds
      assert.ok(credit>=0 && credit<=Math.max(0,playedFromJump)+.01)
      await p.click('[data-search]')
      await p.fill('.search-input input','चांद छोटा बड़ा क्यों दिखता है?')
      await wait(p,'[data-moment="phases"]')
      await checkSearchLines(p)
      await screen(p,'search-hindi-'+width)
      await p.click('[data-moment="phases"][data-topic="1"]')
      await movie(p)
      await playing(p)
      await p.evaluate(()=>document.querySelector('#film').pause())
      assert.ok(Math.abs(await time(p)-10)<2)
      await p.click('[data-tab=transcript]')
      await p.click('[data-find-here]')
      assert.equal(await p.getAttribute('[data-scope="here"]','aria-pressed'),'true')
      assert.equal(await p.textContent('.moments h3'),'Recent sections')
      assert.equal(await p.locator('.moments button').count(),1)
      assert.equal(await p.getAttribute('.moments button','data-topic'),'0')
      assert.equal(await p.locator('.moments .search-line').count(),0)
      await screen(p,'recent-sections-'+width)
      await p.fill('.search-input input','waxing and waning')
      await p.waitForFunction(()=>document.querySelector('.search-status')?.textContent.includes('No close match so far'))
      assert.equal(await p.locator('.moments button,.titles a').count(),0)
      await p.click('[data-scope="all"]')
      await wait(p,'[data-moment="phases"][data-topic="2"]')
      await p.click('[data-scope="here"]')
      await p.fill('.search-input input','चांद छोटा बड़ा क्यों दिखता है?')
      await wait(p,'[data-moment="phases"][data-topic="0"]')
      assert.equal(await p.locator('[data-moment]').count(),1)
      await checkSearchLines(p,10)
      await screen(p,'search-so-far-'+width)
      await p.click('[data-moment]')
      await playing(p)
      await p.evaluate(()=>document.querySelector('#film').pause())
      assert.ok(await time(p)<2)
      assert.equal(await p.getAttribute('[data-tab=transcript]','aria-selected'),'true')
      step('Search so far excludes later results and replays in place at '+width+' px')
      step('English and Hindi moment search opens the exact chapter, including after enrolment at '+width+' px')
    }else{
      assert.match(await p.textContent('.search-status'),/unavailable/)
      await press(p,'Escape')
      step('Optional on-device search absent. Title search available.')
    }
    await p.click('.avatar')
    await p.click('[data-reset]')
    await p.click('[data-confirm]')
    await wait(p,'[data-interests]')
    // Create two real graded questions. Replaying an answer in the browser cannot advance the clock.
    await p.evaluate(async()=>{
      const post=(path,body)=>fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(async r=>{
        if(!r.ok)throw Error(await r.text())
        return r.json()
      })
      await post('path',{course:'sky'})
      await post('view',{lesson:'phases',position:24,ranges:[[0,24]]})
      for(const topic of [0,1]){
        const q=await post('study',{lesson:'phases',at:24,kind:'quiz',topic})
        const answer=await post('check',{id:q.id,choice:topic})
        if(!answer.counts || answer.correct!==Boolean(topic))throw Error('Incorrect test setup')
      }
    })
    assert.equal((await state(p)).review.due.length,0)
    clock(86401)
    await p.reload()
    await wait(p,'.review-now')
    await screen(p,'next-day-'+width)
    // Two reviews are due, so their order is Orbit's estimate, and the full list says so.
    // The missed idea still comes first.
    const queued=(await state(p)).review
    assert.deepEqual([queued.estimated,queued.due.map(r=>r.topic)],[true,[0,1]])
    await p.click('.avatar')
    await wait(p,'.review-queue')
    assert.ok((await p.textContent('.review-queue .small-note')).endsWith('First is the one Orbit estimates you are most likely to miss.'))
    assert.equal(await p.locator('.review-queue .queued').count(),2)
    await screen(p,'review-order-'+width)
    await p.goBack()
    await wait(p,'.review-now')
    await p.click('.review-now [data-later]')
    await wait(p,'.later-dialog [data-mark]')
    assert.equal(await p.isDisabled('[data-mark]'),true)
    assert.equal((await state(p)).review.results.later.total,0)
    await p.click('[data-hint]')
    await wait(p,'.lesson-hint')
    await screen(p,'later-hint-'+width)
    await p.click('.later-dialog [data-choice="0"]')
    await p.click('[data-mark]')
    await wait(p,'.later-dialog .result.pass')
    let report=(await state(p)).review
    assert.equal(report.due.length,1)
    assert.equal(report.hints,1)
    assert.deepEqual(report.results.later,{correct:1,total:1})
    await screen(p,'later-pass-'+width)
    await p.click('.later-dialog [data-later]')
    await wait(p,'[data-snooze]')
    await p.click('[data-snooze]')
    await p.waitForFunction(()=>!document.querySelector('dialog').open && !document.querySelector('.review-now'))
    clock(2*86401)
    await p.click('.avatar')
    await wait(p,'.review-queue')
    // One review is due now. One needs no order, so nothing is said about an estimate.
    assert.equal((await state(p)).review.estimated,false)
    assert.ok(!(await p.textContent('.review-queue .small-note')).includes('estimates'))
    // A review answered after its hint had help. It is listed under With help, where the figure counts it.
    const halves=await p.locator('.pair .half').evaluateAll(all=>all.map(h=>[...h.querySelectorAll('.review-list a small')].map(s=>s.textContent)))
    const tally=(await state(p)).summary
    assert.deepEqual(halves.map(rows=>rows.length),[tally.helped.total,tally.own.total])
    assert.equal(halves[0].filter(text=>text.includes('Later review with a hint')).length,1)
    assert.ok(halves[1].every(text=>!text.includes('with a hint')),halves[1].join())
    await p.click('.answer-summary summary')
    await screen(p,'history-'+width)
    await p.click('.review-queue [data-later]')
    await p.click('.later-dialog [data-choice="0"]')
    await p.click('[data-mark]')
    await wait(p,'.later-dialog .result:not(.pass)')
    await p.click('.later-dialog [data-play]')
    await movie(p)
    await playing(p)
    await p.evaluate(()=>document.querySelector('#film').pause())
    assert.ok(Math.abs(await time(p)-10)<2)
    report=(await state(p)).review
    assert.deepEqual(report.results.later,{correct:1,total:2})
    assert.equal(report.due.length,0)
    assert.equal(report.open.length,1)
    assert.equal(report.open[0].topic,1)
    await p.click('[data-tab=practice]')
    await p.click('#pane-practice [data-topics]')
    await p.click('#pane-practice [data-explain="0"]')
    await p.click('[data-clip]')
    await wait(p,'.explanation-dialog video')
    await p.waitForFunction(()=>document.querySelector('video.explanation')?.readyState>=2)
    assert.equal(await p.locator('.beats li').count(),3)
    await p.click('[data-step="2"]')
    await p.waitForFunction(()=>document.querySelector('video.explanation').currentTime>=12)
    assert.equal(await p.locator('.timed [aria-current=step]').getAttribute('data-step'),'2')
    await p.locator('video.explanation').evaluate(v=>{v.currentTime=17;v.pause()})
    await p.waitForFunction(()=>!document.querySelector('video.explanation').seeking)
    assert.equal(await p.evaluate(()=>document.querySelector('#pane-practice').scrollWidth<=document.querySelector('#pane-practice').clientWidth+1),true)
    await screen(p,'source-replay-'+width)
    await p.click('.explanation-dialog [data-source]')
    await playing(p)
    assert.ok(await time(p)<2)
    assert.deepEqual((await state(p)).review,report)
    step('Hide, undo, restore, next-day hint, two questions, snooze and topic-specific replay at '+width+' px')
  }catch(err){await p.screenshot({path:path('personalised-failed-'+width),fullPage:true});throw err}
  finally{await p.close();clock(0)}
}

async function nextLessons(browser,width){
  const p=await pageFor(browser,width,850,width<500)
  try{
    await p.goto(base)
    await wait(p,'.course-order')
    const cards=()=>p.locator('.course-order + .grid .course-card').evaluateAll(links=>links.map(l=>l.hash))
    assert.deepEqual(await cards(),['#course/sky','#course/optics','#course/maps'])
    await p.click('.course-order summary')
    // The explanation names only what decided the order: the time away, gaps between visits, or order alone.
    const by=(await state(p)).nextCoursesBy
    assert.ok(['session','timing','sequence'].includes(by),'nextCoursesBy: '+by)
    assert.equal((await p.locator('.course-order p').textContent()).trim(),{
      session:'Orbit uses the order you watched lessons, the time between visits and how long it has been since your last one. Each course keeps its own plan.',
      timing:'Orbit uses the order you watched lessons and the time between visits. Each course keeps its own plan.',
      sequence:'Orbit uses the order you watched lessons. Each course keeps its own plan.'}[by])
    await screen(p,'next-lessons-'+width)
    const saved=await p.evaluate(async()=> (await fetch('/api/view',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({lesson:'contours',position:12,ranges:[[9,12]]})})).ok)
    assert.ok(saved)
    await p.reload()
    await wait(p,'.course-order')
    assert.equal((await cards())[0],'#course/maps')
    for (const [lesson,from] of [['phases',13],['mixing',7]]) {
      const ok=await p.evaluate(async([lesson,from])=>(await fetch('/api/view',{method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({lesson,position:from+1,ranges:[[from,from+1]]})})).ok,[lesson,from])
      assert.ok(ok)
    }
    await p.reload()
    await wait(p,'.course-order')
    const ordered=(await state(p)).nextCourses
    assert.deepEqual(await cards(),ordered.map(id=>'#course/'+id))
    assert.deepEqual([...ordered].sort(),['maps','optics','sky'])
    await p.click('.course-order summary')
    await p.click('.course-order a')
    await p.uncheck('[name=signals]')
    await p.click('#preferences [type=submit]')
    await eventually(p,async()=>(await (await fetch('/api/state')).json()).signals===false)
    await p.click('.wordmark')
    await wait(p,'.feature')
    assert.equal(await p.locator('.course-order').count(),0)
    assert.deepEqual((await state(p)).nextCourses,[])
    step('Next lessons reorder after a visit and respect the activity switch at '+width+' px')
  } finally { await p.close() }
}
// A change made outside the page's own controls, with the browser's cookies.
const send=(page,path,body)=>page.evaluate(async([path,body])=>{
  const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  if(!r.ok)throw Error(path+' '+r.status)
  return r.json()
},[path,body])
// As the page does it: a restore says which student is on screen and what is saved for the one restored.
const restore=(page,id)=>page.evaluate(async id=>{
  const s=await (await fetch('/api/state')).json()
  const r=await fetch('/api/persona',{method:'POST',headers:{'Content-Type':'application/json','X-Orbit-Shown':s.shown},
    body:JSON.stringify({id,restore:true,was:{[id]:s.personas.find(p=>p.id===id).version ?? null}})})
  if(!r.ok)throw Error('restore '+r.status)
  return r.json()
},id)

// Saved ids can name a course or a lesson that has left the catalogue, for example a hidden
// lecture course after lectures are switched off. Every page skips them.
async function shrunkCatalogue(browser){
  const page=await pageFor(browser,1280,900)
  try{
    await page.goto(base)
    await wait(page,'.feature')
    await restore(page,'asha')
    const real=(await state(page)).picks[0]
    await send(page,'suggestion',{course:real,hidden:true})
    await page.route('**/api/state',async route=>{
      const response=await route.fetch()
      const s=await response.json()
      s.hidden=['left-the-catalogue',...s.hidden]
      s.picks=['left-the-catalogue',...s.picks]
      s.sessions=[...s.sessions,{id:'gone',title:'Recording of a withdrawn lesson',course:'sky',start:'2020-01-01T10:00',minutes:30,
        provider:'zoom',ended:true,recordingLesson:'left-the-catalogue',simulated:true,joinUrl:'https://zoom.example/j/1'}]
      await route.fulfill({response,json:s})
    })
    await page.goto(local('#profile'))
    await page.reload()
    await wait(page,'#preferences')
    assert.deepEqual(await page.locator('[data-restore]').evaluateAll(list=>list.map(b=>b.dataset.restore)),[real])
    assert.equal(await page.locator('[data-reset]').count(),1)
    await screen(page,'profile-shrunk')
    await page.click('.wordmark')
    await wait(page,'.manage-hidden')
    assert.equal((await page.textContent('.manage-hidden')).trim(),'Manage hidden suggestions (1)')
    assert.ok(await page.locator('.suggestion').count()>0)
    assert.equal(await page.getByText('Recording of a withdrawn lesson').count(),0)
    await page.click('nav a[href="#explore"]')
    await wait(page,'.suggestion')
    await page.unroute('**/api/state')
    await send(page,'suggestion',{course:real,hidden:false})
    step('A hidden course, a suggestion and a class recording that left the catalogue are skipped on the profile, dashboard and explore pages')
  }catch(err){await page.screenshot({path:path('shrunk-failed'),fullPage:true});throw err}
  finally{await page.close()}
}

// A teacher rewords a question while the learner has it open. The answer is refused, the dead question
// goes, and Test yourself asks for the new wording. On a Hindi page the edit is in English and says why.
async function changedQuestion(browser){
  const page=await pageFor(browser,1280,900)
  const helper=async()=>(await page.textContent('#pane-practice .helper')).trim()
  try{
    await page.goto(base)
    await wait(page,'.feature')
    await restore(page,'asha')
    const lesson=(await state(page)).courses.flatMap(c=>c.lessons).find(l=>l.id==='rotation')
    // Paused inside the second chapter, only the first is open, so every question is about it.
    const at=lesson.chapters[0].end+1
    assert.ok(at<lesson.chapters[1].end)
    const pause=async()=>{
      await movie(page)
      await page.locator('#film').evaluate((v,t)=>{v.pause();v.currentTime=t},at)
      await page.waitForFunction(()=>!document.querySelector('#film').seeking && !document.querySelector('.pause-tools [data-quiz]').disabled)
    }
    const studies=[]
    page.on('request',r=>{if(r.url().endsWith('/api/study'))studies.push(r.postDataJSON())})
    const ask=async()=>{
      const [reply]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/study')),page.click('.pause-tools [data-quiz]')])
      await wait(page,'#pane-practice .question')
      return reply.json()
    }
    await page.goto(local('#watch/rotation'))
    await page.reload()
    await pause()
    const first=await ask()
    assert.equal(first.topic,0)
    const old=await page.textContent('#pane-practice .question')
    const wording='Which view explains a tree sweeping past a slow merry-go-round?'
    await send(page,'teacher/enter',{code:process.env.ORBIT_TEST_CODE})
    await send(page,'teacher/review',{key:'rotation.0.'+(first.followUp?'recheck':'quiz'),action:'edit',changes:{question:wording}})
    await send(page,'teacher/leave',{})
    await page.click('[data-option="0"]')
    provoked.add('400 /api/check')
    await page.click('[data-submit]')
    await wait(page,'#pane-practice .changed')
    assert.equal(provoked.size,0,'the answer to a reworded question was accepted')
    assert.equal((await page.textContent('.changed')).trim(),'Your teacher has changed this question. Start a new check.')
    assert.equal(await page.locator('#pane-practice :is([data-option],[data-submit],.question)').count(),0,'the withdrawn question is still on screen')
    assert.ok(await page.locator('.changed').evaluate(node=>node===document.activeElement))
    assert.equal(await page.locator('#pane-practice [data-prepared="0"]').count(),1)
    await page.locator('#toast.visible').waitFor({state:'detached'})
    await screen(page,'question-changed')
    assert.equal(studies.length,1)
    await ask()
    assert.equal(studies.length,2,'Test yourself did not ask for a new question')
    assert.notEqual(old,wording)
    assert.equal(await page.textContent('#pane-practice .question'),wording)
    step('A question reworded while open is dropped with one line, and Test yourself fetches the new wording')

    await page.click('[data-lang="hi"]')
    await page.waitForFunction(()=>document.documentElement.lang==='hi')
    await pause()
    const edited=await ask()
    assert.deepEqual([edited.lang,edited.edited],['en',true])
    assert.equal(await helper(),'आपके शिक्षक ने इसे बदला है, इसलिए यह अंग्रेज़ी में है।')
    // Text that is in English for any other reason says only that, and blames no one.
    await page.route('**/api/study',async route=>{
      const response=await route.fetch()
      await route.fulfill({response,json:{...await response.json(),edited:false}})
    })
    await page.reload()
    await pause()
    await ask()
    assert.equal(await helper(),'यह हिस्सा अभी अंग्रेज़ी में है।')
    await screen(page,'hindi-english-only')
    await page.unroute('**/api/study')
    await page.click('[data-option="1"]')
    await page.click('[data-submit]')
    await wait(page,'.result')
    await send(page,'language',{lang:'en'})
    step('On a Hindi page an edited question says the teacher changed it. Other English text only says it is in English')
  }catch(err){await page.screenshot({path:path('changed-failed'),fullPage:true});throw err}
  finally{await page.close()}
}

;(async()=>{
  const browser=await chromium.launch({...browserArgs,headless:true})
  const page=await pageFor(browser,1440,960)
  try{
    for(const width of [1320,390])await nextLessons(browser,width)
    if(!process.argv.includes("--profiles")){
    await desktop(page)
    await newLearner(browser)
    await hindi(browser)
    await liveClass(browser)
    await otherTab(browser)
    await restoreOverFilm(browser)
    await recovery(browser)
    await unavailableExtras(browser)
    await mobile(browser)
    }
    for(const width of [1320,390])await personalised(browser,width)
    if(!process.argv.includes("--profiles")){
    await shrunkCatalogue(browser)
    await changedQuestion(browser)
    }
    const violations=audit.flatMap(a=>a.violations)
    assert.deepEqual(errors,[])
    assert.equal(violations.length,0,'Accessibility issues found, see output/playwright/audit.json')
    step('No browser errors or external requests. '+audit.length+' WCAG-tagged axe scans clear.')
  }catch(err){
    console.error('Page',page.url(),errors)
    await page.screenshot({path:path('failed'),fullPage:true})
    throw err
  }finally{
    fs.writeFileSync(out+'/audit.json',JSON.stringify(audit,null,2))
    await browser.close()
  }
})().catch(err=>{console.error(err);process.exitCode=1})
