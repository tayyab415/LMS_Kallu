/** The course tutor and its voice in a real browser, against a stand-in service on this machine. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const base=process.env.ORBIT_URL, offline=process.env.ORBIT_OFFLINE_URL
const patience=Number(process.env.ORBIT_TIMEOUT)
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base||!offline)throw Error('Run python3 tests/run_ask_ui.py')
const out='.local/ask-ui'
fs.mkdirSync(out,{recursive:true})
const audit=[], errors=[]
// A refusal a step is about to provoke, as "status path". Each entry excuses one response.
const provoked=new Set()
const step=name=>console.log('✓ '+name)
const clock=seconds=>fs.writeFileSync(process.env.ORBIT_TEST_CLOCK,String(seconds))

async function pageFor(browser,width,height,origin=base,touch=false){
  const context=await browser.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,reducedMotion:'reduce',permissions:['microphone']})
  const page=await context.newPage()
  page.setDefaultTimeout(patience||8000)
  page.on('pageerror',err=>errors.push(err.message))
  page.on('console',m=>{if(m.type()==='error' && !/Failed to load resource/.test(m.text()))errors.push('console: '+m.text())})
  page.on('request',req=>{if(!req.url().startsWith(origin) && !req.url().startsWith('data:') && !req.url().startsWith('blob:'))errors.push('External request: '+req.url().split('?')[0])})
  page.on('response',res=>{
    if(res.status()<400)return
    if(!provoked.delete(res.status()+' '+new URL(res.url()).pathname))errors.push(res.status()+' '+res.url())
  })
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  return page
}
async function screen(page,name){
  await page.evaluate(()=>document.fonts.ready)
  assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1),name+' overflows horizontally')
  await page.screenshot({path:`${out}/${name}.png`,fullPage:true,animations:'disabled'})
  const violations=await page.evaluate(async()=>{
    const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
    return r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>[n.target,n.failureSummary])}))
  })
  if(violations.length)console.log(name,'accessibility',JSON.stringify(violations,null,1))
  audit.push({name,violations})
}
const post=(page,route,payload)=>page.evaluate(async([route,payload])=>{
  const r=await fetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
  return r.json()
},[route,payload])
const film=page=>page.waitForFunction(()=>document.querySelector('#film')?.readyState>=2)
const filmTime=page=>page.locator('#film').evaluate(v=>v.currentTime)
// A lesson of the sky course, opened by a learner on that course, with the Ask tab showing.
async function lesson(page,origin,id='phases',lang='en'){
  await page.goto(origin)
  await page.locator('h1').first().waitFor()
  await post(page,'reset',{confirm:true})
  await post(page,'path',{course:'sky'})
  if(lang!=='en')await post(page,'language',{lang})
  await page.goto(origin+'#watch/'+id)
  await page.reload()
  await film(page)
  await page.click('#tab-ask')
  await page.locator('#pane-ask .ask-form').waitFor()
}
const turns=page=>page.locator('.ask-turn')
// Sends a message and waits for its answer (or its refusal) to be on the page.
async function ask(page,words,{by='Enter'}={}){
  const before=await turns(page).count()
  await page.fill('#ask-q',words)
  if(by==='Enter')await page.press('#ask-q','Enter'); else await page.click('[data-ask-send]')
  const turn=turns(page).nth(before)
  await turn.locator('.ask-a').locator('.ask-text,.ask-none,[role=alert],.helper').first().waitFor()
  await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
  return turn
}
const pressed=locator=>locator.getAttribute('aria-pressed')

async function noService(browser){
  const page=await pageFor(browser,1320,900,offline)
  try{
    await lesson(page,offline)
    assert.match(await page.locator('.ask-scope').textContent(),/The tutor is not connected on this server/)
    for(const absent of ['[data-ask-frame]','[data-ask-file]','[data-ask-mic]','.ask-starter'])assert.equal(await page.locator(absent).count(),0,absent)
    assert.match(await page.locator('.ask-privacy').textContent(),/does not keep your questions/)
    const turn=await ask(page,'What do waxing and waning mean?')
    assert.equal(await turn.locator('.ask-who').nth(1).textContent(),'From the course')
    assert.match(await turn.locator('blockquote').first().textContent(),/waxing/)
    assert.equal(await turn.locator('[data-ask-listen]').count(),0)
    assert.equal(await turn.locator('[data-ask-more]').count(),0)
    await turn.locator('[data-jump]').first().click()
    await page.waitForFunction(()=>{const v=document.querySelector('#film');return !v.paused && v.currentTime>=20})
    await page.locator('#film').evaluate(v=>v.pause())
    const none=await ask(page,'What is the capital of France?')
    assert.match(await none.locator('.ask-none').textContent(),/No section of this course matches/)
    await screen(page,'offline')
    // A prepared explanation keeps its voice: its clip ships with the app, so nothing is asked of a service.
    let spoke=0
    page.on('request',r=>{if(r.url().endsWith('/api/speak'))spoke++})
    await page.locator('#film').evaluate(v=>{v.currentTime=29.5;return v.play()})
    await page.waitForFunction(()=>document.querySelector('#film').ended || document.querySelector('#film').currentTime>=29.9)
    await page.locator('#film').evaluate(v=>v.pause())
    await page.click('#tab-practice')
    await page.click('#pane-practice [data-topics]')
    await page.locator('#pane-practice [data-explain]').first().click()
    const explain=page.locator('.explanation-dialog [data-listen]')
    await explain.waitFor()
    const clip=page.waitForResponse(r=>/\/voice\/[a-f0-9]{64}\.mp3$/.test(new URL(r.url()).pathname))
    await explain.click()
    assert.ok([200,206].includes((await clip).status()))
    await page.waitForFunction(()=>document.querySelector('[data-listen]')?.getAttribute('aria-pressed')==='true')
    assert.equal((await explain.textContent()).trim(),'Stop')
    await screen(page,'offline-explanation-listen')
    await explain.click()
    assert.equal(await pressed(explain),'false')
    assert.equal(spoke,0)
    await page.click('.explanation-dialog [data-close]')
    step('With no service connected the course answers in its own words and offers no picture or microphone. Prepared explanations are still read aloud from the clips shipped with the app')
  }finally{await page.context().close()}
}

async function conversation(browser){
  const page=await pageFor(browser,1320,900)
  try{
    await lesson(page,base)
    assert.deepEqual(await page.locator('.tabs [role=tab]').allTextContents(),['Course map','Transcript','Practice','Ask'])
    // The tab list is one stop: arrows move within it, End reaches Ask.
    await page.focus('#tab-map')
    await page.keyboard.press('End')
    assert.equal(await page.evaluate(()=>document.activeElement.id),'tab-ask')
    await page.keyboard.press('ArrowRight')
    assert.equal(await page.evaluate(()=>document.activeElement.id),'tab-map')
    await page.keyboard.press('ArrowLeft')
    assert.equal(await page.evaluate(()=>document.activeElement.id),'tab-ask')
    assert.match(await page.locator('.ask-scope').textContent(),/Each part of an answer cites the section it rests on\. Anything that goes past the course is marked/)
    assert.equal(await page.locator('.ask-starter').count(),4)
    assert.match(await page.locator('.ask-starter').first().textContent(),/“A sunlit sphere”/)
    await screen(page,'ask-empty')
    // The starters follow the lesson: at 0:14 they name the second section.
    await page.locator('#film').evaluate(v=>{v.currentTime=14})
    await page.waitForFunction(()=>/“Our changing view”/.test(document.querySelector('.ask-starter').textContent))
    const sent=page.waitForRequest(r=>r.url().endsWith('/api/ask'))
    await page.locator('.ask-starter').first().click()
    const first=(await sent).postDataJSON()
    assert.deepEqual(Object.keys(first).sort(),['at','earlier','lesson','q'])
    assert.equal(first.lesson,'phases')
    assert.ok(Math.abs(first.at-14)<1)
    assert.deepEqual(first.earlier,[])
    const one=turns(page).first()
    await one.locator('.ask-text').waitFor()
    assert.equal(await page.locator('.ask-starter').count(),0)
    assert.equal(await one.locator('.ask-who').nth(1).textContent(),'Tutor')
    assert.match(await one.locator('.ask-text p').first().textContent(),/The section “Our changing view” says this directly\./)
    assert.equal(await one.locator('.ask-sources li').count(),1)
    assert.equal(await one.locator('blockquote').textContent(),'As the Moon orbits Earth, we see the sunlit half from different angles.')
    assert.match(await one.locator('.ask-source p').textContent(),/Our changing view.*0:10/s)
    for(const [tool,name] of [['frame','This frame'],['file','Picture'],['mic','Speak']]){
      assert.equal(await page.locator(`[data-ask-${tool}]`).getAttribute('aria-label'),name)
      assert.equal(await page.locator(`[data-ask-${tool}]`).getAttribute('title'),name)
    }
    // The conversation scrolls inside the panel: the page itself stays one screen tall, and the box stays in view.
    assert.ok(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+1),'the page grew past the screen')
    assert.ok(await page.locator('#ask-q').evaluate(box=>{const r=box.getBoundingClientRect();return r.top>0 && r.bottom<innerHeight}))
    assert.ok(await one.evaluate(turn=>{const body=turn.closest('.ask-body').getBoundingClientRect(), r=turn.getBoundingClientRect();return r.top>=body.top-1 && r.top<body.bottom}),'the new exchange starts in view')
    await one.locator('.ask-sources img.still').evaluate(img=>img.complete && img.naturalWidth>0 || new Promise((ok,no)=>{img.onload=ok;img.onerror=no}))
    assert.deepEqual(await one.locator('[data-ask-more]').allTextContents(),['Go deeper','Worked example','Test me'])
    assert.match(await one.locator('.quiz-footer').textContent(),/The quotes are checked against the course\. The wording around them is not\./)
    await screen(page,'ask-answer')
    // Replay plays the cited moment in the lesson beside the answer.
    await one.locator('[data-jump]').click()
    await page.waitForFunction(()=>{const v=document.querySelector('#film');return !v.paused && v.currentTime>=10 && v.currentTime<14})
    await page.locator('#film').evaluate(v=>v.pause())

    // A follow-up carries the conversation so far, and parts that go past the course are marked.
    const next=page.waitForRequest(r=>r.url().endsWith('/api/ask'))
    await one.locator('[data-ask-more=deeper]').click()
    const second=(await next).postDataJSON()
    assert.equal(second.earlier.length,1)
    assert.equal(second.earlier[0].q,first.q)
    assert.match(second.earlier[0].a,/says this directly/)
    const two=turns(page).nth(1)
    await two.locator('.ask-text').waitFor()
    assert.match(await two.locator('.ask-text p').first().textContent(),/^Following your earlier message/)
    assert.equal(await two.locator('.ask-beyond .chip').textContent(),'Beyond the course')
    assert.match(await two.locator('.ask-beyond p').textContent(),/L\{e\^\(at\)\} = 1\/\(s - a\)/)
    assert.match(await two.locator('.quiz-footer').textContent(),/Parts marked “Beyond the course” come from the AI's general knowledge and are not checked/)
    // Only the newest answer offers follow-ups.
    assert.equal(await one.locator('[data-ask-more]').count(),0)

    // Test me: the tutor asks, the learner answers in their own words.
    await two.locator('[data-ask-more=test]').click()
    const three=turns(page).nth(2)
    await three.locator('.ask-check').waitFor()
    assert.match(await three.locator('.ask-check').textContent(),/Your turn.*why is a crescent Moon not a smaller Moon\?/s)
    assert.equal(await three.locator('[data-ask-more=test]').count(),0)
    const graded=page.waitForRequest(r=>r.url().endsWith('/api/ask'))
    await ask(page,'Because the whole Moon is still there. We only see part of the lit half.',{by:'button'})
    const answered=(await graded).postDataJSON()
    assert.match(answered.earlier.at(-1).a,/why is a crescent Moon not a smaller Moon\?$/)
    assert.ok(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+1),'the page grew past the screen')
    await screen(page,'ask-test-me')

    // A section of another lesson is cited by name and opens there, with the conversation kept.
    const far=await ask(page,'How does this connect to an eclipse?')
    assert.equal(await far.locator('.ask-sources li').count(),2)
    const link=far.locator('.ask-sources a[data-ask-follow]')
    assert.match(await link.textContent(),/^Open in /)
    assert.match(await link.getAttribute('href'),/^#watch\/eclipse\/\d$/)
    assert.equal(await far.locator('.ask-sources [data-jump]').count(),1)
    const count=await turns(page).count()
    await link.click()
    await page.waitForFunction(()=>location.hash.startsWith('#watch/eclipse'))
    await film(page)
    await page.waitForFunction(()=>document.querySelector('#tab-ask')?.getAttribute('aria-selected')==='true')
    assert.equal(await turns(page).count(),count)
    // In the lesson it now sits in, that source is replayed in place. The source from the lesson just
    // left has become a link back: its Replay would move this film to a time in another film.
    const linked=to=>page.waitForFunction(to=>document.querySelector('.ask-turn:last-child .ask-sources a[data-ask-follow]')
      ?.getAttribute('href').startsWith('#watch/'+to+'/'),to)
    await linked('phases')
    const kept=turns(page).last()
    assert.equal(await kept.locator('.ask-sources [data-jump]').count(),1)
    assert.match(await kept.locator('.ask-sources a[data-ask-follow]').getAttribute('href'),/^#watch\/phases\/\d$/)
    assert.match(await kept.locator('.ask-sources li').filter({has:page.locator('a[data-ask-follow]')}).locator('.ask-where').textContent(),/ · /)
    // Every earlier answer cites the lesson just left, so none of them offers a replay here.
    assert.equal(await page.locator('.ask-turn [data-jump]').count(),1)
    assert.ok(await page.locator('.ask-turn a[data-ask-follow]').count()>=2)
    await page.goBack()
    await page.waitForFunction(()=>location.hash==='#watch/phases')
    await film(page)
    await page.click('#tab-ask')
    await linked('eclipse')
    assert.equal(await turns(page).count(),count)
    assert.equal(await turns(page).first().locator('a[data-ask-follow]').count(),0)

    // Shift+Enter makes a line, Enter sends. Nothing a model or a learner writes becomes markup.
    await page.fill('#ask-q','First line')
    await page.press('#ask-q','Shift+Enter')
    await page.keyboard.type('<script>document.title="broken"</script> second line')
    assert.equal(await turns(page).count(),count)
    await page.press('#ask-q','Enter')
    const raw=turns(page).nth(count)
    await raw.locator('.ask-text').waitFor()
    assert.match(await raw.locator('.ask-q p').textContent(),/First line\n<script>/)
    assert.match(await raw.locator('.ask-beyond p').textContent(),/<img src=x onerror=/)
    assert.equal(await page.locator('.ask-log script,.ask-log img[src=x]').count(),0)
    assert.notEqual(await page.title(),'broken')

    // What the course does not cover, what could not be checked, and a service that fails once.
    const outside=await ask(page,'What is the capital of France?')
    assert.match(await outside.locator('.ask-none').textContent(),/That is outside this course, so the tutor has not answered it\./)
    assert.equal(await outside.locator('.ask-sources,[data-ask-listen],[data-ask-more]').count(),0)
    const invented=await ask(page,'Give me an invented quote.')
    assert.equal(await invented.locator('.ask-beyond').count(),1)
    assert.equal(await invented.locator('.ask-sources,blockquote,.ask-cite').count(),0)
    provoked.add('503 /api/ask')
    const failed=await ask(page,'Fail once, please.')
    assert.equal(await failed.locator('[role=alert]').textContent(),'The AI service did not answer. Try again.')
    await failed.locator('[data-ask-again]').click()
    await turns(page).last().locator('.ask-text').waitFor()
    assert.equal(await page.locator('.ask-log [role=alert]').count(),0)
    // Too short to be a question: said beside the box, nothing sent.
    await page.fill('#ask-q','?')
    await page.press('#ask-q','Enter')
    assert.equal(await page.locator('.ask-status').textContent(),'Ask in a sentence or two.')
    await page.fill('#ask-q','')
    await page.click('[data-ask-clear]')
    assert.equal(await turns(page).count(),0)
    assert.equal(await page.locator('.ask-starter').count(),4)
    assert.ok(await page.locator('[data-ask-clear]').isHidden())
    step('Starters follow the lesson. Answers cite checked sections, mark what goes past the course, carry follow-ups, test the learner, and link other lessons')
  }finally{await page.context().close()}
}

async function pictures(browser){
  const page=await pageFor(browser,1320,900)
  try{
    await lesson(page,base)
    await page.locator('#film').evaluate(v=>{v.currentTime=16})
    // The paused frame: named by its time, read by the server from the lesson file.
    await page.click('[data-ask-frame]')
    assert.equal(await pressed(page.locator('[data-ask-frame]')),'true')
    assert.match(await page.locator('.ask-attached').textContent(),/The lesson at 0:16/)
    // The lesson moves on before the question is sent. The question is still about the frame attached.
    await page.locator('#film').evaluate(v=>{v.currentTime=4})
    const framed=page.waitForRequest(r=>r.url().endsWith('/api/ask'))
    const turn=await ask(page,'What is this frame showing?')
    const body=(await framed).postDataJSON()
    assert.equal(body.frame,true)
    assert.ok(Math.abs(body.at-16)<.5,'frame asked for at '+body.at)
    assert.equal('picture' in body,false)
    assert.match(await turn.locator('.ask-beyond p').textContent(),/I read the picture you attached \(frame\)/)
    assert.ok(await page.locator('.ask-attached').isHidden())
    assert.equal(await pressed(page.locator('[data-ask-frame]')),'false')
    // The learner's own picture: shrunk in the browser, shown beside the question, removable before sending.
    const picture=await page.evaluate(()=>{
      const c=document.createElement('canvas');c.width=2400;c.height=1600
      const pen=c.getContext('2d');pen.fillStyle='#246';pen.fillRect(0,0,2400,1600);pen.fillStyle='#fff';pen.font='200px sans-serif';pen.fillText('my working',200,800)
      return c.toDataURL('image/png').split(',')[1]
    })
    const file={name:'working.png',mimeType:'image/png',buffer:Buffer.from(picture,'base64')}
    await page.setInputFiles('#pane-ask input[type=file]',file)
    await page.locator('.ask-attached img').waitFor()
    assert.match(await page.locator('.ask-attached').textContent(),/Your picture/)
    await page.click('[data-ask-detach]')
    assert.ok(await page.locator('.ask-attached').isHidden())
    await page.setInputFiles('#pane-ask input[type=file]',file)
    await page.locator('.ask-attached img').waitFor()
    const own=page.waitForRequest(r=>r.url().endsWith('/api/ask'))
    const mine=await ask(page,'Is my working right?')
    const sent=(await own).postDataJSON()
    assert.match(sent.picture,/^data:image\/jpeg;base64,/)
    assert.equal('frame' in sent,false)
    const size=await page.evaluate(url=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok([i.naturalWidth,i.naturalHeight]);i.onerror=no;i.src=url}),sent.picture)
    assert.deepEqual(size,[1024,683])
    assert.match(await mine.locator('.ask-beyond p').textContent(),/I read the picture you attached \(own\)/)
    assert.equal(await mine.locator('.ask-q img').getAttribute('alt'),'Your picture')
    // A file that is not a picture is refused in the browser.
    await page.setInputFiles('#pane-ask input[type=file]',{name:'notes.png',mimeType:'image/png',buffer:Buffer.from('not a picture')})
    await page.waitForFunction(()=>/could not be read/.test(document.querySelector('#toast').textContent))
    assert.ok(await page.locator('.ask-attached').isHidden())
    await screen(page,'ask-pictures')
    step('A question can carry the paused frame or the learner’s own picture, shrunk before it is sent')
  }finally{await page.context().close()}
}

async function voices(browser){
  const page=await pageFor(browser,1320,900)
  try{
    await lesson(page,base)
    // Every microphone the page opens is counted, to see that none is opened twice or left on.
    await page.evaluate(()=>{
      const open=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
      window.mics=[]
      navigator.mediaDevices.getUserMedia=async wanted=>{const stream=await open(wanted);window.mics.push(stream);return stream}
    })
    const live=()=>page.evaluate(()=>window.mics.filter(s=>s.getTracks().some(track=>track.readyState==='live')).length)
    // Speaking: the words come back into the box for the learner to check. Nothing is sent as a question yet.
    const heard=page.waitForRequest(r=>r.url().endsWith('/api/listen'))
    // Two presses before the microphone has opened start one recording, not two.
    await page.evaluate(()=>{const mic=document.querySelector('[data-ask-mic]');mic.click();mic.click()})
    await page.waitForFunction(()=>document.querySelector('[data-ask-mic]').getAttribute('aria-pressed')==='true')
    await page.waitForTimeout(300)
    assert.equal(await page.evaluate(()=>window.mics.length),1)
    assert.match(await page.locator('.ask-status').textContent(),/^Listening\./)
    assert.equal(await page.locator('[data-ask-mic]').getAttribute('aria-label'),'Stop')
    assert.ok(await page.locator('[data-ask-send]').isDisabled())
    await page.waitForTimeout(900)
    await page.click('[data-ask-mic]')
    // While the words are on their way nothing can be sent and no second recording can start.
    assert.ok(await page.locator('[data-ask-send]').isDisabled())
    assert.ok(await page.locator('[data-ask-mic]').isDisabled())
    const clip=(await heard).postDataJSON()
    assert.match(clip.type,/^audio\/(webm|mp4|ogg)/)
    assert.ok(clip.audio.length>1000)
    await page.waitForFunction(words=>document.querySelector('#ask-q').value===words,process.env.ORBIT_SPOKEN)
    assert.equal(await page.locator('.ask-status').textContent(),'Check the words, then send.')
    assert.equal(await turns(page).count(),0)
    assert.equal(await page.evaluate(()=>document.activeElement.id),'ask-q')
    assert.equal(await live(),0)
    assert.ok(await page.locator('[data-ask-send]').isEnabled())
    // Spoken words join a draft already in the box. Enter pressed before they arrive sends nothing,
    // so they cannot land in the box of the question after.
    await page.fill('#ask-q','Tell me this:')
    await page.click('[data-ask-mic]')
    await page.waitForFunction(()=>document.querySelector('[data-ask-mic]').getAttribute('aria-pressed')==='true')
    await page.waitForTimeout(900)
    await page.click('[data-ask-mic]')
    await page.press('#ask-q','Enter')
    await page.waitForFunction(words=>document.querySelector('#ask-q').value==='Tell me this: '+words,process.env.ORBIT_SPOKEN)
    assert.equal(await turns(page).count(),0)
    assert.equal(await page.evaluate(()=>window.mics.length),2)
    assert.equal(await live(),0)
    await page.fill('#ask-q',process.env.ORBIT_SPOKEN)
    await page.press('#ask-q','Enter')
    const turn=turns(page).first()
    await turn.locator('.ask-text').waitFor()

    // Listening: the answer plays, the button becomes Stop, and a second press ends it.
    const listen=turn.locator('[data-ask-listen]')
    const made=page.waitForResponse(r=>r.url().endsWith('/api/speak'))
    await listen.click()
    const src=(await (await made).json()).src
    assert.match(src,/^\/voice\/[a-f0-9]{64}\.mp3$/)
    await page.waitForFunction(()=>document.querySelector('[data-ask-listen]').getAttribute('aria-pressed')==='true')
    assert.equal((await listen.textContent()).trim(),'Stop')
    await listen.click()
    assert.equal(await pressed(listen),'false')
    assert.equal((await listen.textContent()).trim(),'Listen')
    // A second listen uses the clip already made. Playing the lesson stops the voice.
    let spoke=0
    page.on('request',r=>{if(r.url().endsWith('/api/speak'))spoke++})
    await listen.click()
    await page.waitForFunction(()=>document.querySelector('[data-ask-listen]').getAttribute('aria-pressed')==='true')
    await page.locator('#film').evaluate(v=>v.play())
    await page.waitForFunction(()=>document.querySelector('[data-ask-listen]').getAttribute('aria-pressed')==='false')
    await page.locator('#film').evaluate(v=>v.pause())
    assert.equal(spoke,0)
    // Left to play, the clip ends and the button goes back to Listen on its own.
    await listen.click()
    await page.waitForFunction(()=>document.querySelector('[data-ask-listen]').getAttribute('aria-pressed')==='true')
    await page.waitForFunction(()=>document.querySelector('[data-ask-listen]').getAttribute('aria-pressed')==='false',null,{timeout:8000})

    // A long answer is read piece by piece, each asked for as the one before it plays.
    const pieces=[]
    page.on('request',r=>{if(r.url().endsWith('/api/speak'))pieces.push(r.postDataJSON().piece)})
    const long=await ask(page,'Give me the long version.')
    await long.locator('[data-ask-listen]').click()
    await page.waitForFunction(()=>[...document.querySelectorAll('[data-ask-listen]')].at(-1).getAttribute('aria-pressed')==='true')
    await page.waitForFunction(()=>[...document.querySelectorAll('[data-ask-listen]')].at(-1).getAttribute('aria-pressed')==='false',null,{timeout:20000})
    assert.ok(pieces.length>=3,'pieces asked for: '+pieces)
    assert.deepEqual(pieces,pieces.map((_,i)=>i))
    // Leaving the tab while a clip plays stops it: there would be no way to stop it from there.
    await long.locator('[data-ask-listen]').click()
    await page.waitForFunction(()=>[...document.querySelectorAll('[data-ask-listen]')].at(-1).getAttribute('aria-pressed')==='true')
    await page.click('#tab-map')
    await page.waitForFunction(()=>[...document.querySelectorAll('[data-ask-listen]')].at(-1).getAttribute('aria-pressed')==='false')
    await page.click('#tab-ask')
    await screen(page,'ask-voice')

    // A prepared explanation can be listened to as well, and going back stops it.
    await page.locator('#film').evaluate(v=>{v.currentTime=29.5;return v.play()})
    await page.waitForFunction(()=>document.querySelector('#film').ended || document.querySelector('#film').currentTime>=29.9)
    await page.locator('#film').evaluate(v=>v.pause())
    await page.click('#tab-practice')
    await page.click('#pane-practice [data-topics]')
    await page.locator('#pane-practice [data-explain]').first().click()
    const explain=page.locator('.explanation-dialog [data-listen]')
    await explain.waitFor()
    await explain.click()
    await page.waitForFunction(()=>document.querySelector('[data-listen]')?.getAttribute('aria-pressed')==='true')
    await screen(page,'explanation-listen')
    await page.click('.explanation-dialog [data-close]')
    await page.waitForFunction(()=>!document.querySelector('.explanation-dialog'))
    step('A spoken question is written out for checking. Answers and explanations are read aloud, piece by piece when long, and stop when the lesson plays')
  }finally{await page.context().close()}
}

async function reviewHelp(browser){
  const page=await pageFor(browser,1320,900)
  try{
    await lesson(page,base)
    await post(page,'view',{lesson:'phases',position:30,ranges:[[0,30]]})
    const item=await post(page,'study',{lesson:'phases',topic:1,kind:'quiz',at:30})
    await post(page,'check',{id:item.id,choice:0})
    clock(24*60*60+60)
    await page.reload()
    await film(page)
    await page.click('#tab-ask')
    await page.locator('#film').evaluate(v=>{v.currentTime=14})
    await page.waitForFunction(()=>/“Our changing view”/.test(document.querySelector('.ask-starter')?.textContent ?? ''))
    const turn=await ask(page,'Explain this section again.')
    assert.match(await turn.locator('.ask-hint').textContent(),/A review is due on Our changing view\. This answer counts as help with it, the same as opening its hint\./)
    await screen(page,'ask-review-help')
    step('An answer that covers a topic with a review due says that it counts as help')
  }finally{clock(0);await page.context().close()}
}

async function inHindi(browser,width){
  const page=await pageFor(browser,width,width>500?900:844,base,width<500)
  try{
    await lesson(page,base,'phases','hi')
    assert.equal(await page.locator('#tab-ask').textContent(),'पूछें')
    assert.equal(await page.locator('#pane-ask h2').textContent(),'ट्यूटर से पूछें')
    assert.equal(await page.locator('.ask-starter').count(),4)
    const turn=await ask(page,'इस हिस्से की मुख्य बात क्या है?',{by:'button'})
    assert.equal(await turn.locator('.ask-text').getAttribute('lang'),'hi')
    assert.equal(await turn.locator('.ask-who').nth(1).textContent(),'ट्यूटर')
    assert.match(await turn.locator('blockquote').textContent(),/[ऀ-ॿ]/)
    assert.equal((await turn.locator('[data-ask-listen]').textContent()).trim(),'सुनें')
    const tested=page.locator('[data-ask-more=test]')
    await tested.click()
    await turns(page).nth(1).locator('.ask-check').waitFor()
    assert.match(await turns(page).nth(1).locator('.ask-check').textContent(),/अब आपकी बारी/)
    await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
    // No label is cut off or pushed out at this width.
    for(const tab of await page.locator('.tabs [role=tab]').all()){
      assert.ok(await tab.evaluate(b=>b.scrollWidth<=b.clientWidth+1),'tab label fits: '+await tab.textContent())
    }
    for(const tool of await page.locator('.ask-tools button').all())assert.ok((await tool.boundingBox()).height>=44)
    await screen(page,'ask-hindi-'+width)
    step('In Hindi the panel, the answer and its voice are Hindi, with every control in reach at '+width+' px')
  }finally{await page.context().close()}
}

async function phone(browser){
  const page=await pageFor(browser,390,844,base,true)
  try{
    await lesson(page,base)
    const turn=await ask(page,'How does this connect to an eclipse? Go deeper.',{by:'button'})
    assert.equal(await turn.locator('.ask-sources li').count(),2)
    // On a phone the page scrolls, not the panel, and the newest exchange is brought into view.
    assert.ok(await turn.evaluate(node=>{const r=node.getBoundingClientRect();return r.bottom>0 && r.top<innerHeight}))
    for(const control of await page.locator('#pane-ask button:visible,#pane-ask a:visible,#pane-ask summary').all()){
      const box=await control.boundingBox()
      assert.ok(box.height>=44 || box.width>=44,'touch target: '+await control.textContent())
    }
    await screen(page,'ask-phone')
    step('On a phone the conversation, its sources and every control fit the screen')
  }finally{await page.context().close()}
}

;(async()=>{
  const browser=await chromium.launch({...(fs.existsSync(executablePath)?{executablePath}:{}),headless:true,
    // A generated tone stands in for the microphone, and audio may play without a click.
    args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--autoplay-policy=no-user-gesture-required']})
  try{
    await noService(browser)
    await conversation(browser)
    await pictures(browser)
    await voices(browser)
    await reviewHelp(browser)
    for(const width of [1320,390])await inHindi(browser,width)
    await phone(browser)
    assert.deepEqual(errors,[])
    assert.equal(audit.flatMap(a=>a.violations).length,0,'Accessibility issues found, see '+out+'/audit.json')
    step('No browser errors and no request left this machine. '+audit.length+' WCAG-tagged axe scans clear.')
  }catch(err){
    console.error(errors)
    for(const context of browser.contexts())for(const page of context.pages())await page.screenshot({path:out+'/failed.png',fullPage:true}).catch(()=>{})
    throw err
  }finally{
    fs.writeFileSync(out+'/audit.json',JSON.stringify(audit,null,2))
    await browser.close()
  }
})().catch(err=>{console.error(err);process.exitCode=1})
