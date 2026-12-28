/** A one-hour lecture in the learner UI: library shelf, playback, transcript, search so far and gated practice. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const base=process.env.ORBIT_URL
// A loaded machine needs longer than the default: ORBIT_TIMEOUT=30000 python tests/run_lecture_ui.py
const patience=Number(process.env.ORBIT_TIMEOUT)||10000
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base)throw Error('Run python3 tests/run_lecture_ui.py')
const out='output/playwright'
fs.mkdirSync(out,{recursive:true})
const errors=[], refused=[], audit=[]
const step=name=>console.log('✓ '+name)

async function screen(page,name){
  await page.evaluate(()=>document.fonts.ready)
  assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1),name+' overflows horizontally')
  await page.screenshot({path:`${out}/${name}.png`,fullPage:true,animations:'disabled'})
  const violations=await page.evaluate(async()=>{
    const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
    return r.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>[n.target,n.failureSummary])}))
  })
  audit.push(name)
  assert.deepEqual(violations,[],name+' has accessibility issues')
}

;(async()=>{
  const browser=await chromium.launch({...(fs.existsSync(executablePath)?{executablePath}:{}),headless:true})
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'})
  page.setDefaultTimeout(patience)
  page.on('pageerror',err=>errors.push(err.message))
  page.on('request',req=>{if(!req.url().startsWith(base))errors.push('External request: '+req.url().split('?')[0])})
  // The one refusal this run expects is practice on a section no teacher has approved.
  page.on('response',res=>{if(res.status()>=400)(res.url().endsWith('/api/study')?refused:errors).push(res.status()+' '+res.url())})
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  const wait=sel=>page.locator(sel).first().waitFor({state:'visible'})
  const text=sel=>page.locator(sel).first().innerText()
  const clock=()=>page.locator('.timestamp b').textContent()
  const film=fn=>page.locator('#film').evaluate(fn)
  async function pauseAt(sec,label){
    await page.locator('#film').evaluate((v,s)=>{v.pause();v.currentTime=s},sec)
    await page.waitForFunction(l=>document.querySelector('.timestamp b').textContent===l,label)
  }
  const near=sec=>page.waitForFunction(s=>Math.abs(document.querySelector('#film').currentTime-s)<3,sec)
  try{
    await page.goto(base)
    await wait('.lectures .course-card')
    const shelf=await text('.lectures')
    for(const part of ['Lecture library','Coding','Local · CC BY-NC-SA 4.0'])assert.ok(shelf.includes(part),'missing '+part)
    assert.equal(await page.locator('.lectures .course-card').count(),1)
    assert.equal(await page.locator('.course-card').count(),7)
    assert.equal(await page.locator('.suggestion',{hasText:'Coding'}).count(),0)
    await screen(page,'lecture-dashboard-1440')
    await page.goto(base+'#explore')
    await wait('.lectures .course-card')
    assert.equal(await page.locator('.collection:not(.lectures) .course-card',{hasText:'Coding'}).count(),0)
    step('The lecture library lists the pack with its source, apart from courses and suggestions')

    await page.click('.lectures .course-card')
    await wait('[data-enrol]')
    assert.ok((await text('.facts')).includes('Local, CC BY-NC-SA 4.0'))
    assert.equal(await page.locator('[data-plan]').count(),0)
    await page.click('[data-enrol]')
    await wait('#film')
    assert.equal(await film(v=>new URL(v.src).pathname),'/lectures/loops/loops.mp4')
    assert.equal(await film(v=>v.preload),'metadata')
    assert.equal(await page.locator('#film track').getAttribute('src'),'/lectures/loops/loops.vtt')
    assert.ok((await text('.timestamp')).includes('1:01:00'))
    assert.ok((await text('.lesson-head p')).includes('Local · CC BY-NC-SA 4.0'))
    assert.ok((await text('.credit-line')).includes('Fixture lecture'))
    await page.waitForFunction(()=>document.querySelectorAll('.cues [data-cue]').length===7)
    await page.click('#tab-transcript')
    await pauseAt(3601,'1:00:01')
    const line=()=>text('.cues [aria-current=true]')
    assert.match(await line(),/1:00:00\s+Now the loop variable reaches its last value\./)
    await page.keyboard.press('k')
    await page.waitForFunction(()=>document.querySelector('.cues [aria-current=true]')?.textContent.includes('stops when the test fails'),null,{timeout:patience+10000})
    assert.match(await clock(),/^1:00:0\d$/)
    assert.equal(await page.locator('.cues [aria-current=true]').count(),1)
    assert.ok(await page.locator('.cues [aria-current=true]').evaluate(b=>{
      const a=b.getBoundingClientRect(), box=b.closest('ol').getBoundingClientRect()
      return a.top>=box.top-1 && a.bottom<=box.bottom+1
    }),'the current line is outside the list')
    step('The hour-long lesson plays from the pack with h:mm:ss times, and the transcript follows the speaker')
    await page.click('.cues [data-cue="1"]')
    await near(100)
    assert.match(await line(),/1:40\s+The while loop/)

    await pauseAt(3609,'1:00:09')
    await page.click('[data-find-here]')
    const hits=async()=>page.locator('[data-moment]').evaluateAll(list=>list.map(b=>({start:b.dataset.start,line:b.querySelector('.search-line')?.textContent||''})))
    const settled=()=>page.waitForFunction(()=>{
      const s=document.querySelector('.search-status')?.textContent
      return s && !s.startsWith('Looking')
    })
    await page.fill('.search-input input','loop')
    await wait('[data-start]')
    for(const query of ['loop','recursion calls the function again']){
      await page.fill('.search-input input',query)
      await settled()
      for(const hit of await hits()){
        assert.ok(Number(hit.start)<3609,query+' reached '+hit.start)
        assert.ok(hit.line.startsWith('“') && !hit.line.includes('Recursion'),query+' showed '+hit.line)
      }
    }
    await page.fill('.search-input input','while loop condition')
    await wait('[data-start]')
    const first=page.locator('[data-start]').first()
    assert.ok((await first.innerText()).includes('while loop checks its condition'))
    const start=Number(await first.getAttribute('data-start'))
    await first.click()
    await near(start)
    assert.equal(await page.locator('#dialog').evaluate(d=>d.open),false)
    step('Search so far shows the line that was said, never later text, and jumps to it')

    await pauseAt(3609,'1:00:09')
    await page.click('.pause-options [data-quiz]')
    await wait('.topic')
    // Nothing is approved yet, so no section is offered, and nothing is asked of the server.
    const topics=()=>page.locator('.topic').evaluateAll(list=>list.map(b=>[b.disabled,b.querySelector('small').textContent]))
    assert.deepEqual(await topics(),[[true,'Your teacher hasn’t approved this yet'],[true,'Your teacher hasn’t approved this yet'],
      [true,'Practice opens at 1:00:20'],[true,'Practice opens at 1:01:00']])
    await page.click('.pause-options [data-topics]')
    await wait('.topic[data-explain]')
    assert.deepEqual((await topics()).map(t=>t[0]),[true,true,true,true])
    assert.equal(refused.length,0)
    await screen(page,'lecture-unapproved-1440')
    step('A section with nothing approved is not offered, and says the teacher has not approved it yet')

    const teacher=(steps)=>page.evaluate(async([code,steps])=>{
      const post=(path,body)=>fetch('/api/teacher/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>{
        if(!r.ok)throw Error(path+' '+r.status)
      })
      await post('enter',{code})
      for(const key of steps)await post('review',{key,action:'approve'})
      await post('leave',{})
    },[process.env.ORBIT_TEST_CODE,steps])
    // Only the question is approved. The open list catches up without a reload.
    await teacher(['loops.1.quiz'])
    await page.click('.pause-options [data-quiz]')
    await wait('.topic[data-prepared="1"]:enabled')
    assert.deepEqual((await topics()).map(t=>t[0]),[true,false,true,true])
    await page.click('.topic[data-prepared="1"]')
    await wait('#pane-practice .question')
    assert.equal(await text('#pane-practice .question'),'Question 1?')
    assert.equal((await text('#pane-practice .origin')).trim(),'AI-drafted, approved by your teacher')
    await page.click('[data-option="0"]')
    await page.click('[data-submit]')
    await wait('.verdict')
    assert.equal(await page.locator('#pane-practice [data-prepared]').count(),0)
    assert.equal(await page.locator('#pane-practice [data-explain]').count(),0,'an unapproved explanation is offered')
    assert.ok((await text('#pane-practice .practice-menu')).includes('hasn’t approved an explanation'))
    // The section has one question, so the review does not promise a different one.
    const hint=await text('.review-hint')
    assert.ok(hint.includes('This section has one question') && !hint.includes('different question'),hint)
    assert.equal(await page.locator('[data-finish]').count(),0)
    await screen(page,'lecture-missed-1440')
    // Once the lecture counts as watched, the review can be closed.
    await page.evaluate(()=>fetch('/api/view',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({lesson:'loops',position:3609,ranges:[[0,3660]]})}).then(r=>{if(!r.ok)throw Error('view '+r.status)}))
    await page.reload()
    await wait('[data-finish]')
    assert.equal((await text('[data-finish]')).trim(),'Mark as reviewed')
    await page.click('[data-finish]')
    await page.locator('.review-hint').waitFor({state:'detached'})
    step('After the teacher approves the question it appears. A missed one-question section can be marked as reviewed')

    await teacher(['loops.1.explain'])
    await page.waitForFunction(()=>document.querySelector('#film').readyState>=1)
    await pauseAt(3609,'1:00:09')
    await page.click('.pause-options [data-topics]')
    await wait('.topic[data-explain="1"]:enabled')
    await page.click('.topic[data-explain="1"]')
    await wait('.explanation-dialog')
    assert.equal((await text('.explanation-dialog .origin')).trim(),'AI-drafted, approved by your teacher')
    assert.equal(await page.locator('.beats li').count(),3)
    assert.equal(await page.locator('[data-clip]').count(),0)
    assert.equal(refused.length,0)
    await screen(page,'lecture-explanation-1440')
    await page.click('#tab-transcript')
    await page.click('.parts summary')
    assert.deepEqual(await page.locator('.parts small').allInnerTexts(),
      ['Your teacher hasn’t approved this yet','Practice open','Practice opens at 1:00:20','Practice opens at 1:01:00'])
    await screen(page,'lecture-transcript-1440')
    step('The approved explanation appears, labelled as AI-drafted and approved')

    await page.setViewportSize({width:390,height:844})
    await page.reload()
    await page.waitForFunction(()=>document.querySelectorAll('.cues [data-cue]').length===7)
    await page.click('#tab-transcript')
    await screen(page,'lecture-transcript-390')
    await page.click('[data-lang="hi"]')
    await page.locator('.caption-note').waitFor({state:'attached'})
    await page.click('#tab-transcript')
    await wait('.caption-note')
    assert.equal(await page.evaluate(()=>document.documentElement.lang),'hi')
    assert.equal(await page.locator('#film track').getAttribute('srclang'),'en')
    assert.equal(await page.locator('.transcript-lines').getAttribute('lang'),'en')
    assert.ok((await text('.caption-note')).includes('हिंदी कैप्शन उपलब्ध नहीं हैं'))
    await screen(page,'lecture-hindi-390')
    // The library question exists in English only and nobody edited it. The page says it is in
    // English and does not say a teacher changed it.
    await page.waitForFunction(()=>document.querySelector('#film').readyState>=1)
    await pauseAt(3609,'1:00:09')
    await page.click('.pause-options [data-quiz]')
    await wait('.topic[data-prepared="1"]:enabled')
    await page.click('.topic[data-prepared="1"]')
    await wait('#pane-practice .question')
    assert.equal(await page.locator('#pane-practice .question').getAttribute('lang'),'en')
    assert.equal((await text('#pane-practice .helper')).trim(),'यह हिस्सा अभी अंग्रेज़ी में है।')
    await screen(page,'lecture-hindi-question-390')
    await page.click('[data-lang="en"]')
    await page.waitForFunction(()=>document.documentElement.lang==='en')
    step('A Hindi page keeps the English captions and says so. An unedited English question is not blamed on the teacher')

    await page.setViewportSize({width:320,height:640})
    for(const route of ['#watch/loops','#today','#explore','#course/coding']){
      await page.goto(base+route)
      await page.reload()
      await wait(route.startsWith('#watch')?'#film':'h1')
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),route+' scrolls sideways at 320')
    }
    await page.goto(base+'#watch/loops')
    await wait('.ctrl-full')
    assert.ok(await page.locator('.ctrl-full').evaluate(b=>b.getBoundingClientRect().right<=innerWidth+1),'controls are cut off at 320')
    assert.deepEqual(errors,[])
    step('No sideways scroll at 320, no browser errors or external requests. '+audit.length+' axe scans clear.')
  }catch(err){
    console.error('Page',page.url(),errors,refused)
    await page.screenshot({path:`${out}/lecture-failed.png`,fullPage:true})
    throw err
  }finally{
    await browser.close()
  }
})().catch(err=>{console.error(err);process.exitCode=1})
