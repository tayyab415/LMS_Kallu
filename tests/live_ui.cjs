// Explicitly billable. Two optional activities, up to four requests to the provider.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')
if (!process.argv.includes('--live')) throw Error('Add --live to request two new examples.')
const base='http://127.0.0.1:8765/'
const out='.local/live-check'
fs.mkdirSync(out,{recursive:true})
;(async()=>{
  const binary=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
  const browser=await chromium.launch(fs.existsSync(binary)?{executablePath:binary}:{})
  const page=await browser.newPage({viewport:{width:1440,height:960},reducedMotion:'reduce'})
  const failures=[]
  let count=0
  page.setDefaultTimeout(55000)
  page.on('request',req=>{
    if (!req.url().startsWith(base)) failures.push('non-local request')
    if(req.url().endsWith('/api/study') && req.postDataJSON().fresh) count++
  })
  page.on('pageerror',err=>failures.push(err.message))
  const state=async()=>await (await page.request.get(base+'api/state')).json()
  const study=async(selector)=>{
    const sent=page.waitForResponse(r=>r.url()===base+'api/study' && r.request().postDataJSON().fresh)
    await page.click(selector)
    const response=await sent
    assert.equal(response.status(),200)
    return response.json()
  }
  try{
    await page.goto(base+'#watch/phases')
    await page.waitForFunction(()=>document.querySelector('#film')?.currentTime===13)
    await page.click('.pause-tools [data-quiz]')
    await page.click('[data-option="2"]')
    const checked=page.waitForResponse(r=>r.url()===base+'api/check')
    await page.click('[data-submit]')
    let result=await (await checked).json()
    assert.equal(result.counts,true)
    await page.waitForSelector('.result.pass')
    const before=await state()
    const q=await study('[data-another]')
    await page.waitForSelector('.question')
    assert.equal(q.counts,false)
    assert.equal(q.topic,0)
    if(q.live){
      await page.click('[data-option="1"]')
      const submitted=page.waitForResponse(r=>r.url()===base+'api/check')
      await page.click('[data-submit]')
      result=await (await submitted).json()
      assert.equal(result.counts,false)
    }else{
      await page.waitForSelector('.feedback [role=status]')
      assert.equal(await page.locator('.result.pass').count(),1)
      assert.equal(await page.locator('[data-submit]').count(),0)
    }
    await page.waitForSelector('.feedback details')
    await page.click('.feedback summary')
    await page.screenshot({path:out+'/question.png',fullPage:true})
    await page.click('.feedback [data-explain]')
    await page.waitForSelector('.explanation-dialog [data-more]')
    const replay=await study('[data-more]')
    await page.waitForFunction(()=>document.querySelector('video.explanation')?.readyState>=2)
    const v=await page.locator('video.explanation').evaluate(v=>[v.currentSrc,v.duration,v.videoWidth,v.videoHeight])
    assert.deepEqual(v,[new URL(replay.video,base).href,18,1152,648])
    assert.equal(replay.topic,0)
    assert.equal(await page.locator('.explanation-dialog [role=status]').count(),replay.live?0:1)
    await page.click('.source-note summary')
    assert.ok((await page.textContent('.source-note p')).includes(replay.quote))
    const after=await state()
    for(const c of after.courses){
      const original=before.courses.find(prev=>prev.id===c.id)
      assert.deepEqual(c.path,original.path)
      assert.deepEqual(c.lessons.map(l=>l.checks),original.lessons.map(l=>l.checks))
    }
    await page.screenshot({path:out+'/explanation.png',fullPage:true})
    const ch=before.courses.find(c=>c.id==='sky').lessons.find(l=>l.id==='phases').chapters[0]
    for(const quote of [result.quote,replay.quote])assert.ok([ch.text,ch.visual].some(s=>s.includes(quote)))
    const report={question:q.question,choices:q.choices,answer:result.answer,reason:result.explanation,steps:replay.steps,
                  questionLive:q.live,explanationLive:replay.live,video:v.slice(1),count,failures}
    fs.writeFileSync(out+'/smoke.json',JSON.stringify(report,null,2))
    console.log({questionLive:q.live,explanationLive:replay.live,video:v.slice(1),count,failures})
    assert.equal(count,2)
    assert.deepEqual(failures,[])
    // A withheld extra is acceptable only when the original remains usable
    // and the UI explicitly says so. Keep the two actual outcomes in the log.
  }finally{await browser.close()}
})().catch(err=>{console.error(err.message);process.exitCode=1})
