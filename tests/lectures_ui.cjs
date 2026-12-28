/** Real lectures in YouTube's embed, driven through Orbit's own controls. One browser at a time.
 *  Scenarios: desktop, phone, standin, batches, blocked, embeds (all by default), and real-section on request. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const base=process.env.ORBIT_URL
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base)throw Error('Run python3 tests/run_lectures_ui.py')
const out='.local/lectures-ui'
fs.mkdirSync(out,{recursive:true})
const only=process.argv.slice(2)
const wants=name=>!only.length || only.includes(name)
const bank=JSON.parse(fs.readFileSync('content/lecture-bank.json','utf8'))
const lectures=JSON.parse(fs.readFileSync('content/lectures.json','utf8'))
const report={errors:[],refused:[],policy:[],pageRequests:new Set(),frameHosts:new Set(),embeds:[],audit:[]}
const local=p=>new URL(p,base).toString()
const step=name=>console.log('✓ '+name)
const sleep=ms=>new Promise(r=>setTimeout(r,ms))

async function pageFor(browser,width,height,touch=false,block=false){
  const context=await browser.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,reducedMotion:'reduce'})
  if(block)await context.route(/^https?:\/\/([\w-]+\.)*(youtube\.com|youtube-nocookie\.com|ytimg\.com|googlevideo\.com|ggpht\.com)\//,route=>route.abort())
  const page=await context.newPage()
  page.setDefaultTimeout(15000)
  page.on('pageerror',err=>report.errors.push(err.message))
  page.on('response',res=>{if(res.url().startsWith(base)&&res.status()>=400)report.refused.push(res.status()+' '+res.url().slice(base.length-1))})
  page.on('console',msg=>{
    if(/Content Security Policy|Refused to (load|frame|execute)/i.test(msg.text()) && msg.location().url.startsWith(base))
      report.policy.push(msg.text().slice(0,200))
  })
  page.on('request',req=>{
    const url=req.url()
    if(url.startsWith(base)||url.startsWith('data:')||url.startsWith('blob:'))return
    // The page itself may ask for the player script and the frame. Everything else is YouTube's own frame.
    if(req.frame()===page.mainFrame()&&!req.isNavigationRequest())report.pageRequests.add(url.split('?')[0].replace(/\/s\/player\/.*/,'/s/player/…'))
    else report.frameHosts.add(new URL(url).host.replace(/^rr\d+---sn-[\w-]+\./,'rr….'))
  })
  await page.addInitScript(()=>{
    window.__csp=[]
    addEventListener('securitypolicyviolation',ev=>window.__csp.push(ev.violatedDirective+' '+ev.blockedURI))
  })
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  return page
}
async function shot(page,name,audit=false){
  assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1),name+' overflows horizontally')
  await page.screenshot({path:`${out}/${name}.png`,animations:'disabled'})
  if(!audit)return
  const violations=await page.evaluate(async()=>{
    const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
    return r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target.join(' '))}))
  })
  report.audit.push({name,violations})
}
const post=(page,path,body)=>page.evaluate(async([path,body])=>{
  const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  return r.json()
},[path,body])
const lesson=async(page,id)=>(await page.evaluate(async()=>(await fetch('/api/state')).json()))
  .courses.flatMap(c=>c.lessons).find(l=>l.id===id)
const clock=page=>page.locator('.timestamp b').evaluate(b=>{const [m,s]=b.textContent.split(':').map(Number);return m*60+s})
const clockAt=(page,from,to=from,timeout=15000)=>page.waitForFunction(([a,b])=>{
  const [m,s]=document.querySelector('.timestamp b').textContent.split(':').map(Number)
  return m*60+s>=a && m*60+s<=b},[from,to],{timeout})
const playing=page=>page.locator('.stage:not(.paused)').waitFor()
const paused=page=>page.locator('.stage.paused').waitFor()
const mmss=n=>`${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`
async function open(page,id,start){
  await page.goto(local('#watch/'+id))
  await page.locator('.lecture-frame iframe').waitFor()
  await clockAt(page,start,start,20000)      // the controls draw the start once the player answers
}
async function fresh(page){
  await page.goto(base,{waitUntil:'networkidle'})   // the first visit creates the learner's record
  await post(page,'reset',{confirm:true})
  for(const course of ['linalg','laplace','sky'])await post(page,'path',{course,budget:null})
  await page.reload()      // the page keeps its own copy of the learner's courses
}

// YouTube gives a headless browser only about the first minute of a video, so the checks
// against the real player stay inside that minute. The stand-in below covers a whole section.
async function desktop(browser){
  const page=await pageFor(browser,1440,900)
  await fresh(page)
  await page.goto(local('#explore'))
  await page.locator('.course-card').first().waitFor()
  const titles=await page.locator('.course-card h3').allTextContents()
  assert.ok(titles.includes('Laplace transforms')&&titles.includes('Essence of linear algebra'),titles.join())
  await shot(page,'01-explore-desktop')
  await page.goto(local('#course/linalg'))
  await page.locator('.course-credit').waitFor()
  assert.match(await page.locator('.course-credit').textContent(),/Lectures by 3Blue1Brown, played from YouTube/)
  assert.equal(await page.locator('.lesson-list li').count(),6)
  await shot(page,'02-course-desktop',true)
  step('both lecture courses are listed with their creator')

  // la-span: sections 0:32–1:41, 3:02–4:25 and 6:54–9:31 of a 9:59 lecture.
  const posted=[]
  page.on('request',req=>{if(req.url().endsWith('/api/view'))posted.push(req.postDataJSON().position)})
  await open(page,'la-span',32)
  const frame=page.locator('.lecture-frame iframe')
  assert.match(await frame.getAttribute('src'),/^https:\/\/www\.youtube-nocookie\.com\/embed\/k7RM-ot2NWY\?/)
  assert.match(await page.locator('.lecture-credit').textContent(),/Lecture by 3Blue1Brown/)
  assert.equal(await page.locator('.lecture-credit a').getAttribute('href'),'https://www.youtube.com/watch?v=k7RM-ot2NWY')
  assert.equal(await page.locator('.rail .part').count(),3)
  assert.equal(await page.locator('.pause-note').textContent(),'Practice opens when you finish a section')
  assert.ok(await page.locator('.pause-options [data-quiz]').isDisabled())
  await shot(page,'03-lecture-ready-desktop',true)
  step('lecture page opens at its first section with the credit line')

  const box=await page.locator('.seek').boundingBox()
  await page.mouse.move(box.x+box.width*200/599,box.y+box.height/2)
  assert.match(await page.locator('.preview-time').textContent(),/3:[12]\d · /)
  await page.mouse.move(box.x+box.width*10/599,box.y+box.height/2)
  assert.match(await page.locator('.preview-time').textContent(),/Not in this course/)
  await page.locator('.peek-button').hover()
  await page.locator('#peek-details').waitFor()
  assert.match(await page.locator('#peek-details').textContent(),/Up next/)
  await shot(page,'04-what-comes-next-desktop')
  await page.mouse.move(200,700)
  step('hover shows the section under the pointer and what comes next')

  await page.locator('.centre-play').click()
  await playing(page)
  await clockAt(page,34,40)
  await page.locator('#stage').focus()
  // Captions are the creator's own, drawn by YouTube. Orbit's button decides whether they show.
  const embed=page.frames().find(f=>f.url().startsWith('https://www.youtube-nocookie.com/embed/'))
  const captionText=()=>embed.evaluate(()=>[...document.querySelectorAll('.ytp-caption-segment')].map(e=>e.textContent).join(' '))
  await sleep(1600)
  assert.equal(await captionText(),'','captions showed before the learner asked for them')
  await page.keyboard.press('c')
  await embed.waitForFunction(()=>document.querySelector('.ytp-caption-segment')?.textContent,null,{timeout:6000})
  await shot(page,'05-lecture-playing-desktop')
  await page.keyboard.press('c')
  await embed.waitForFunction(()=>!document.querySelector('.ytp-caption-segment'),null,{timeout:6000})
  step('C shows and hides the creator’s captions in the embed')
  await page.keyboard.press('k')
  await paused(page)
  const before=await clock(page)
  assert.ok(before>=35&&before<=52,'paused at '+before)
  await sleep(1200)
  let saved=await lesson(page,'la-span')
  assert.ok(saved.seconds>=2&&saved.seconds<=before-32+1,`counted ${saved.seconds}s after playing 0:32 to ${mmss(before)}`)
  assert.deepEqual(saved.done,[false,false,false])
  step(`real playback from Orbit’s play button: 0:32 to ${mmss(before)}, ${saved.seconds}s counted`)
  await page.keyboard.press('j')
  await clockAt(page,before-11,before-9)
  await page.keyboard.press('l')
  await clockAt(page,before-1,before+1)
  await shot(page,'06-lecture-paused-desktop',true)
  step('K pauses, J and L move ten seconds')

  // Seeking to the end must not mark the lecture watched or open practice.
  const counted=saved.seconds
  await page.keyboard.press('End')
  await clockAt(page,599)
  await sleep(1500)
  saved=await lesson(page,'la-span')
  assert.equal(saved.watched,false)
  assert.ok(saved.seconds<=counted+1,'seconds after the seek: '+saved.seconds)
  assert.deepEqual(saved.done,[false,false,false])
  assert.ok(await page.locator('.pause-options [data-quiz]').isDisabled())
  assert.equal(await page.locator('.pause-note').textContent(),'Practice opens when you finish a section')
  await shot(page,'07-seek-to-end-desktop')
  step(`seek to the end: still ${saved.seconds}s counted, not watched, practice closed`)

  await page.reload()
  await page.locator('.lecture-frame iframe').waitFor()
  await clockAt(page,32,32,20000)            // left at the end, so it opens at the first section again
  const again=await lesson(page,'la-span')
  assert.deepEqual([again.seconds,again.done,again.watched],[saved.seconds,saved.done,false])
  assert.ok(Math.max(...posted)>=598,'places sent to the server: '+posted)   // the end was reported, and it earned nothing
  assert.ok(await page.locator('.pause-options [data-quiz]').isDisabled())
  step(`after reload the ${again.seconds}s are kept and practice is still closed (places sent: ${posted.map(Math.floor)})`)

  // An original film still plays from this machine and asks for nothing outside it.
  const outside=report.pageRequests.size
  await page.goto(local('#watch/phases'))
  await page.waitForFunction(()=>document.querySelector('video#film')?.readyState>=2)
  assert.equal(await page.locator('.lecture-frame').count(),0)
  assert.equal(await page.locator('.stage.lecture').count(),0)
  await page.locator('.centre-play').click()
  await playing(page)
  await clockAt(page,2,6)
  await page.locator('#stage').focus()
  await page.keyboard.press('k')
  await paused(page)
  // A film and a lecture share one stage: the control bar sits directly under the picture.
  const [film,bar,stage]=[await page.locator('video#film').boundingBox(),await page.locator('.controls').boundingBox(),await page.locator('#stage').boundingBox()]
  assert.ok(Math.abs(bar.y-(film.y+film.height))<=1&&bar.y+bar.height<=stage.y+stage.height+1,JSON.stringify([film,bar,stage]))
  await shot(page,'08-film-still-plays-desktop')
  assert.equal(report.pageRequests.size,outside)
  step('an original film still plays locally, with its control bar under the picture')
  report.policy.push(...await page.evaluate(()=>window.__csp))
  await page.context().close()
}

// A whole section, a question, the note for a wrong choice, the jump back and a reload.
// With `real` it runs against YouTube itself, which needs a normal (not headless) browser.
// Otherwise a stand-in answers for YouTube's player, with a clock that runs like the real one.
const STANDIN=`(()=>{
const UNSTARTED=-1,ENDED=0,PLAYING=1,PAUSED=2,BUFFERING=3,CUED=5
window.YT={PlayerState:{UNSTARTED,ENDED,PLAYING,PAUSED,BUFFERING,CUED},players:{},get(id){return this.players[id]},Player:class{
  constructor(frame,{events}){Object.assign(this,{frame,events,state:UNSTARTED,time:0,rate:1,since:0})
    frame.id=frame.id||'standin';window.YT.players[frame.id]=this;setTimeout(()=>events.onReady({target:this}),50)}
  now(){return this.state===PLAYING?this.time+(performance.now()-this.since)/1000*this.rate:this.time}
  set(state){this.time=this.now();this.since=performance.now();this.state=state;setTimeout(()=>this.events.onStateChange({data:state}),20)}
  getCurrentTime(){return this.now()} getPlayerState(){return this.state} getPlaybackRate(){return this.rate} getDuration(){return 0}
  setPlaybackRate(r){this.time=this.now();this.since=performance.now();this.rate=r}
  setVolume(){} mute(){} unMute(){} loadModule(){} unloadModule(){} destroy(){}
  seekTo(t){const start=this.state!==PAUSED&&this.state!==PLAYING;this.time=t;this.since=performance.now();if(start)this.set(PLAYING)}
  playVideo(){if(this.state!==PLAYING)this.set(PLAYING)} pauseVideo(){if(this.state===PLAYING)this.set(PAUSED)}
}}
window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady()
})()`
async function section(browser,real){
  const tag=real?'real':'standin'
  const page=await pageFor(browser,1440,900)
  if(!real){
    await page.context().route('https://www.youtube.com/iframe_api',route=>route.fulfill({contentType:'text/javascript',body:STANDIN}))
    await page.context().route('https://www.youtube-nocookie.com/**',route=>route.fulfill({contentType:'text/html',
      body:'<body style="margin:0;height:100vh;display:grid;place-items:center;background:#0c1228;color:#9aa3c7;font:22px system-ui">Stand-in player for this test</body>'}))
  }
  await fresh(page)
  // la-space: sections 1:27–2:46, 2:49–3:24 and 3:29–4:23 of a 4:46 lecture.
  await open(page,'la-space',87)
  await page.locator('.centre-play').click()
  await playing(page)
  await clockAt(page,89,95)
  await page.locator('#stage').focus()
  await page.keyboard.press('k')
  await paused(page)
  await page.keyboard.press('End')
  await clockAt(page,286)
  await sleep(1500)
  let saved=await lesson(page,'la-space')
  assert.equal(saved.watched,false)
  assert.ok(saved.seconds<12,'seconds after the seek: '+saved.seconds)
  assert.deepEqual(saved.done,[false,false,false])
  assert.ok(await page.locator('.pause-options [data-quiz]').isDisabled())
  step(`[${tag}] seek to the end: ${saved.seconds}s counted, not watched, practice closed`)

  // Play the second section through at double speed (35 s of lecture).
  await page.locator('#tab-transcript').click()
  assert.equal(await page.locator('.transcript-lines [data-cue]').count(),3)
  await page.locator('.rate').click()
  await page.locator('[data-rate="2"]').click()
  await page.locator('.transcript-lines [data-cue="1"]').click()
  await playing(page)
  await clockAt(page,169,176)
  await shot(page,`40-section-playing-${tag}`)
  await clockAt(page,205,208,40000)
  await page.locator('#stage').focus()
  await page.keyboard.press('k')
  await paused(page)
  await page.locator('.pause-options [data-quiz]:not([disabled])').waitFor()
  assert.equal(await page.locator('.done-mark').count(),1)
  saved=await lesson(page,'la-space')
  assert.deepEqual(saved.done,[false,true,false])
  assert.equal(saved.watched,false)
  assert.match(await page.locator('.pause-note').textContent(),/^Paused at 3:2\d$/)
  await shot(page,`41-paused-section-finished-${tag}`,true)
  step(`[${tag}] a played section opens practice: ${saved.seconds}s counted, done ${JSON.stringify(saved.done)}`)

  // A question on the finished section, a wrong choice, its note and the jump back.
  await page.locator('.pause-options [data-quiz]').click()
  await page.locator('.question').waitFor()
  const first=bank.study['la-space.1.quiz'], wrong=(first.answer+1)%3
  assert.equal(await page.locator('.question').textContent(),first.question)
  await page.locator(`[data-option="${wrong}"]`).click()
  await page.locator('[data-submit]').click()
  await page.locator('.chosen-note').waitFor()
  assert.equal(await page.locator('.chosen-note').textContent(),bank.feedback['la-space.1.quiz'][0][wrong])
  assert.match(await page.locator('.result [data-jump]').textContent(),/Replay from 2:49/)
  assert.equal(await page.locator('.result .quote-source').textContent(),'From the section notes')
  assert.equal(await page.locator('.result blockquote').textContent(),`“${first.quote}”`)
  await shot(page,`42-wrong-choice-feedback-${tag}`,true)
  await page.locator('.result [data-jump]').click()
  await playing(page)
  await clockAt(page,169,175)
  await page.locator('#stage').focus()
  await page.keyboard.press('k')
  await paused(page)
  step(`[${tag}] wrong choice shows its own note and jumps to 2:49 in the lecture`)
  await page.locator('[data-prepared="1"]').click()
  await page.locator('.question').waitFor()
  const second=bank.recheck['la-space.1.quiz']
  assert.equal(await page.locator('.question').textContent(),second.question)
  await page.locator(`[data-option="${second.answer}"]`).click()
  await page.locator('[data-submit]').click()
  await page.locator('.result.pass').waitFor()
  step(`[${tag}] the follow-up question clears the review`)

  // The jump went back into the section, so nothing is finished before this pause point.
  assert.ok(await page.locator('.pause-options [data-topics]').isDisabled())
  await page.locator('#stage').focus()
  for(let i=0;i<4;i++)await page.keyboard.press('l')
  await page.locator('.pause-options [data-topics]:not([disabled])').waitFor()
  await page.locator('.pause-options [data-topics]').click()
  assert.equal(await page.locator('.topic').count(),1)                 // only the finished section
  await page.locator('.topic').click()
  // The steps open in the study panel. A lecture has no rendered clip or still, so none is offered.
  await page.locator('.explanation-dialog .beats li').nth(2).waitFor()
  assert.equal(await page.locator('.explanation-dialog :is(video,img,[data-clip])').count(),0)
  assert.deepEqual(await page.locator('.explanation-dialog .beats b').allTextContents(),['Step 1','Step 2','Step 3'])
  assert.deepEqual(await page.locator('.explanation-dialog .beats span').allTextContents(),bank.study['la-space.1.explain'].steps)
  assert.equal(await page.locator('.explanation-dialog .source-note summary').textContent(),'Worked steps · Section notes for 2:49')
  await shot(page,`43-explain-steps-${tag}`,true)
  await page.locator('.explanation-dialog [data-close]').click()
  await page.locator('.practice-menu [data-quiz]').waitFor()
  step(`[${tag}] Explain a topic lists only the finished section and shows three steps`)

  // Progress survives a reload.
  const kept=await lesson(page,'la-space')
  await page.reload()
  await page.locator('.lecture-frame iframe').waitFor()
  await clockAt(page,Math.floor(kept.position)-1,Math.floor(kept.position)+1,20000)
  const again=await lesson(page,'la-space')
  assert.deepEqual([again.seconds,again.done,again.position],[kept.seconds,kept.done,kept.position])
  // 2:48 of the 4:46 lecture is used in the course. Only seconds played inside those sections count.
  assert.equal(await page.locator('.watch-stats').textContent(),`${mmss(Math.floor(kept.seconds))} of 2:48 watched · selected sections of a 4:46 lecture`)
  await page.locator('#tab-transcript').click()
  assert.equal(await page.locator('.done-mark').count(),1)
  await shot(page,`44-after-reload-${tag}`)
  step(`[${tag}] after reload: ${again.seconds}s, resumes at ${mmss(Math.floor(again.position))}`)
  report.policy.push(...await page.evaluate(()=>window.__csp))
  await page.context().close()
}

// A long visit with many pauses and seeks leaves more played stretches than one save takes.
// A stub player reports 230 of them. Every one must reach the server, in saves of at most 100,
// and a save that fails must lose none.
const STRETCHES=Array.from({length:230},(_,i)=>[100+i,100.5+i])
const STUB=`export const watchUrl=video=>'https://www.youtube.com/watch?v='+video
export class LectureVideo extends EventTarget{
  constructor(holder){
    super()
    Object.assign(this,{paused:true,ended:false,error:null,readyState:4,currentTime:0,playbackRate:1,volume:1,muted:false,textTracks:[]})
    holder.replaceChildren(document.createElement('iframe'))
    window.__video=this
    setTimeout(()=>this.dispatchEvent(new Event('loadedmetadata')),20)
  }
  get played(){const all=window.__stretches;return {length:all.length,start:i=>all[i][0],end:i=>all[i][1]}}
  async play(){} pause(){} load(){} setCaptions(){} destroy(){}
}`
async function batches(browser){
  const page=await pageFor(browser,1280,800)
  await page.context().route('**/assets/youtube.js',route=>route.fulfill({contentType:'text/javascript',body:STUB}))
  await page.addInitScript(all=>{window.__stretches=all},STRETCHES)
  await fresh(page)
  let failNext=true
  const sent=[], numbers=[], playing=[]
  await page.context().route('**/api/view',route=>{
    sent.push(route.request().postDataJSON().ranges)
    numbers.push(route.request().postDataJSON().n)
    playing.push(route.request().postDataJSON().playing)
    if(failNext){failNext=false;return route.abort()}
    return route.continue()
  })
  // la-span: sections 0:32–1:41, 3:02–4:25 and 6:54–9:31 of a 9:59 lecture.
  await open(page,'la-span',32)
  const pause=async(count)=>{
    await page.evaluate(()=>{window.__video.paused=true;window.__video.dispatchEvent(new Event('pause'))})
    for(let i=0;i<50&&sent.length<count;i++)await sleep(100)
    await sleep(400)
  }
  await pause(1)                                   // the first save fails
  assert.deepEqual(sent.map(r=>r.length),[100])
  assert.equal((await lesson(page,'la-span')).seconds,0)
  await pause(4)                                   // the next one sends everything, 100 at a time
  assert.deepEqual(sent.map(r=>r.length),[100,100,100,30])
  assert.deepEqual(sent.slice(1).flat(),STRETCHES)
  const chapters=lectures.flatMap(c=>c.lessons).find(l=>l.id==='la-span').chapters
  const inside=STRETCHES.reduce((n,[a,b])=>n+chapters.reduce((m,ch)=>m+Math.max(0,Math.min(b,ch.end)-Math.max(a,ch.start)),0),0)
  const saved=await lesson(page,'la-span')
  assert.equal(saved.seconds,inside)               // 42 s: far more than the first 100 stretches hold
  assert.ok(inside>STRETCHES.slice(0,100).reduce((n,[a,b])=>n+chapters.reduce((m,ch)=>m+Math.max(0,Math.min(b,ch.end)-Math.max(a,ch.start)),0),0)+20)
  await pause(5)                                   // nothing new to send
  assert.deepEqual(sent.map(r=>r.length),[100,100,100,30,0])
  // One more stretch, and one that has grown: only those two go.
  await page.evaluate(()=>{window.__stretches.push([400,401]);window.__stretches[0]=[100,100.9]})
  await pause(6)
  assert.deepEqual(sent.at(-1),[[100,100.9],[400,401]])
  // A second save made while a long one is still going waits its turn. It must not be numbered
  // before that one's later parts, or the server takes it for a late copy and drops its position.
  await page.evaluate(()=>{
    for(let i=0;i<150;i++)window.__stretches.push([402+i,402.5+i])
    for(const at of [410,420]){window.__video.currentTime=at;window.__video.dispatchEvent(new Event('pause'))}
  })
  for(let i=0;i<50&&sent.length<9;i++)await sleep(100)
  await sleep(400)
  // The waiting save was made before the first was answered and listed that one's first hundred.
  // By the time it leaves they are delivered, so it sends none of them again.
  assert.deepEqual(sent.slice(6).map(r=>r.length),[100,50,0])
  assert.ok(numbers.every((n,i)=>Number.isInteger(n) && (!i || n>numbers[i-1])),numbers.join())
  assert.equal((await lesson(page,'la-span')).position,420)
  // The stub says "play" the way a real player does: it is not paused while it says so. It is
  // set back to paused straight after, so the save made every five seconds of play stays out
  // of the counts below. The lesson still takes it as having played until the next save.
  await page.evaluate(()=>{
    const v=window.__video
    window.__play=()=>{v.paused=false;v.dispatchEvent(new Event('play'));v.paused=true}
    window.__pause=()=>{v.paused=true;v.dispatchEvent(new Event('pause'))}
  })
  const play=()=>page.evaluate(()=>window.__play())
  const count=async n=>{for(let i=0;i<50&&sent.length<n;i++)await sleep(100);await sleep(400)}
  // A lesson saves the moment it starts, so a page that is behind on its record hears of it
  // before a stretch is watched. A watched part played again leaves no new stretch to send.
  // That save and the pause after it both say the lesson played, so the time away is counted
  // from the pause. A pause with nothing played since says it did not.
  assert.equal(playing[4],false)
  await play()
  await count(10)
  assert.deepEqual([sent.length,sent.at(-1),playing.at(-1)],[10,[],true])
  await pause(11)
  assert.deepEqual([sent.length,sent.at(-1),playing.at(-1)],[11,[],true])
  await pause(12)
  assert.deepEqual([sent.length,sent.at(-1),playing.at(-1)],[12,[],false])
  // A long replay is saved while it is still playing. That save does not end the playing: the
  // pause after it has no new stretch either, and still says the lesson played since.
  await page.evaluate(()=>{window.__video.paused=false;window.__video.dispatchEvent(new Event('play'))})
  await count(13)                                        // the save as it starts
  for(let i=0;i<80&&sent.length<14;i++)await sleep(100)   // the save made every five seconds of play
  assert.deepEqual([sent.length,sent.at(-1),playing.slice(12)],[14,[],[true,true]])
  await pause(15)
  assert.deepEqual([sent.length,sent.at(-1),playing.at(-1)],[15,[],true])
  await pause(16)
  assert.deepEqual([sent.length,sent.at(-1),playing.at(-1)],[16,[],false])
  // Every part of a long save says the same, and what a failed save said is said again: the
  // save after the failed one was made with nothing played since, and still says it played.
  await play()
  await count(17)
  await page.evaluate(()=>{for(let i=0;i<150;i++)window.__stretches.push([553+i/4,553.1+i/4])})
  failNext=true
  await pause(18)
  await pause(20)
  assert.deepEqual([sent.slice(16).map(r=>r.length),playing.slice(16)],[[0,100,100,50],[true,true,true,true]])
  // A save that waits behind one that fails was made before the failure, when nothing had played
  // since. It is the next to leave, so it says what the failed one said.
  await pause(21)
  assert.deepEqual([sent.length,playing.at(-1)],[21,false])
  await play()
  await count(22)
  failNext=true
  await page.evaluate(()=>{for(let i=0;i<2;i++)window.__pause()})
  await count(24)
  assert.deepEqual([sent.length,playing.slice(21)],[24,[true,true,true]])
  // That word is said once. With five saves waiting, the first is the start of a play and fails.
  // The next three follow a play and say so themselves. The last was made with nothing played:
  // the failed one's word has been said by then, and it says nothing played.
  await pause(25)
  assert.deepEqual([sent.length,playing.at(-1)],[25,false])
  failNext=true
  await page.evaluate(()=>{
    window.__play();window.__pause()
    window.__play();window.__pause()
    window.__pause()
  })
  await count(30)
  assert.deepEqual([sent.length,playing.slice(25)],[30,[true,true,true,true,false]])
  // A newly watched stretch is listed by the save made as the lesson starts and by the two
  // made while that one is on its way. Sent again, it would read as watched at the later time.
  // Only the first sends it.
  await page.evaluate(()=>{
    window.__stretches.push([595,596])
    window.__play();window.__pause()
    window.__pause()
  })
  await count(33)
  assert.deepEqual([sent.length,sent.slice(30),playing.slice(30)],[33,[[[595,596]],[],[]],[true,true,false]])
  step(`230 played stretches reach the server in saves of 100, 100 and 30 after a failed save (${saved.seconds}s counted)`)
  await page.context().close()
}

async function phone(browser){
  const page=await pageFor(browser,390,844,true)
  await fresh(page)
  await page.goto(local('#course/laplace'))
  await page.locator('.course-credit').waitFor()
  await shot(page,'20-course-phone',true)
  await open(page,'lt-shift',35)
  assert.match(await page.locator('.lecture-credit').textContent(),/Lecture by Dr\.Gajendra Purohit/)
  await shot(page,'21-lecture-ready-phone',true)
  await page.locator('.centre-play').tap()
  await playing(page)
  await clockAt(page,37,45)
  await shot(page,'22-lecture-playing-phone')
  const size=await page.locator('.lecture-frame iframe').boundingBox()
  assert.ok(size.width>=340 && Math.abs(size.width/size.height-16/9)<.05,JSON.stringify(size))
  await page.locator('.ctrl-toggle').tap()
  await paused(page)
  await page.locator('#tab-transcript').tap()
  await page.locator('.transcript-lines [data-cue]').first().waitFor()
  await page.locator('.side').scrollIntoViewIfNeeded()
  await shot(page,'23-sections-phone',true)
  step('phone width: plays, pauses and lists sections without overflow')
  report.policy.push(...await page.evaluate(()=>window.__csp))
  await page.context().close()
}

// With YouTube blocked the lesson still offers its sections, links out and keeps practice.
async function blocked(browser){
  for(const [name,width,height,touch] of [['desktop',1440,900,false],['phone',390,844,true]]){
    const page=await pageFor(browser,width,height,touch,true)
    await fresh(page)
    await page.goto(local('#watch/la-vectors'))
    await page.locator('.film-error').waitFor()
    assert.match(await page.locator('.film-error').textContent(),/This lecture can’t play here right now/)
    assert.equal(await page.locator('.film-error a').getAttribute('href'),'https://www.youtube.com/watch?v=fNk_zzaMoSs')
    await page.locator('#pane-transcript').waitFor()
    assert.equal(await page.locator('.offline-section').count(),3)
    const links=await page.locator('.offline-section a').evaluateAll(all=>all.map(a=>[a.href,a.target,a.rel,a.textContent.trim()]))
    assert.deepEqual(links.map(l=>l[0]),[172,285,414].map(t=>`https://www.youtube.com/watch?v=fNk_zzaMoSs&t=${t}s`))
    assert.ok(links.every(l=>l[1]==='_blank'&&l[2]==='noopener'&&/^Watch on YouTube at \d:\d\d$/.test(l[3])),JSON.stringify(links))
    assert.equal(await page.locator('.pause-note').textContent(),'Watch a section on YouTube to practise')
    assert.ok(await page.locator('.pause-options [data-quiz]').isDisabled())
    await page.locator('.side').scrollIntoViewIfNeeded()
    await shot(page,`30-blocked-sections-${name}`,true)
    await page.locator('[data-mark="0"]').click()
    await page.locator('.offline-section [data-prepared="0"]').waitFor()
    assert.equal(await page.locator('.pause-note').textContent(),'Practise on the sections you’ve finished')
    await page.locator('.offline-section [data-prepared="0"]').click()
    await page.locator('.question').waitFor()
    const q=bank.study['la-vectors.0.quiz']
    assert.equal(await page.locator('.question').textContent(),q.question)
    await page.locator(`[data-option="${q.answer}"]`).click()
    await page.locator('[data-submit]').click()
    await page.locator('.result.pass').waitFor()
    await shot(page,`31-blocked-practice-${name}`)
    const saved=await lesson(page,'la-vectors')
    assert.deepEqual([saved.seconds,saved.watched,saved.done],[0,false,[true,false,false]])
    await page.locator('#stage').scrollIntoViewIfNeeded()
    await page.locator('.film-error [data-action=reload]').click()
    await page.locator('.film-error').waitFor()
    await shot(page,`32-blocked-stage-${name}`)
    // The other courses are untouched by the block.
    await page.goto(local('#watch/phases'))
    await page.waitForFunction(()=>document.querySelector('video#film')?.readyState>=2)
    assert.deepEqual(report.errors,[])
    await page.context().close()
    step(`YouTube blocked (${name}): section list, links at 2:52, 4:45 and 6:54, practice after a mark`)
  }
}

// Every lecture must be allowed to play in an embed, and be as long as the catalogue says.
// Each one is played for a few seconds from 0:00 (see the note on the first minute above).
async function embeds(browser){
  const page=await pageFor(browser,1280,800)
  await fresh(page)
  for(const l of lectures.flatMap(c=>c.lessons)){
    const row={id:l.id,video:l.source.video,listed:l.source.length}
    try{
      await open(page,l.id,l.chapters[0].start)
      row.actual=await page.evaluate(()=>{
        const id=document.querySelector('.lecture-frame iframe').id
        return id&&window.YT?.get?Math.round(window.YT.get(id).getDuration()):null
      })
      await page.locator('#stage').focus()
      await page.keyboard.press('Home')
      await clockAt(page,0)
      await page.locator('.centre-play').click()
      await playing(page)
      await clockAt(page,2,12,20000)
      await page.locator('#stage').focus()
      await page.keyboard.press('k')
      await paused(page)
      row.ok=!(await page.locator('.film-error').isVisible())&&Math.abs(row.actual-row.listed)<=1
      if(!row.ok)row.error='length differs'
    }catch(err){
      row.ok=false
      row.error=(await page.locator('.film-error').isVisible())?'the embed refused to play':err.message.split('\n')[0]
    }
    report.embeds.push(row)
    console.log((row.ok?'✓':'✗')+` ${l.id} ${l.source.video} listed ${row.listed}s, player says ${row.actual??'?'}s ${row.error||''}`)
  }
  await page.context().close()
}

;(async()=>{
  // HEADED=1 opens a normal browser window. YouTube plays whole lectures there, so `real-section` can run.
  const browser=await chromium.launch({headless:process.env.HEADED!=='1',...(fs.existsSync(executablePath)?{executablePath}:{})})
  let failed=null
  try{
    if(wants('desktop'))await desktop(browser)
    if(wants('phone'))await phone(browser)
    if(wants('standin'))await section(browser,false)
    if(wants('batches'))await batches(browser)
    if(only.includes('real-section'))await section(browser,true)
    if(wants('blocked'))await blocked(browser)
    if(wants('embeds'))await embeds(browser)
  }catch(err){failed=err}
  await browser.close()
  const summary={...report,pageRequests:[...report.pageRequests].sort(),frameHosts:[...report.frameHosts].sort()}
  fs.writeFileSync(out+'/report.json',JSON.stringify(summary,null,1))
  console.log('page requests outside this app:',summary.pageRequests)
  console.log('policy violations:',summary.policy)
  console.log('page errors:',summary.errors)
  console.log('requests this app refused:',summary.refused)
  console.log('accessibility:',summary.audit.map(a=>a.name+' '+(a.violations.map(v=>v.id+'/'+v.nodes.length).join(',')||'clean')))
  if(failed){console.error(failed);process.exit(1)}
  assert.deepEqual(summary.policy,[])
  assert.deepEqual(summary.errors,[])
  assert.ok(summary.pageRequests.every(u=>u==='https://www.youtube.com/iframe_api'||u.startsWith('https://www.youtube.com/s/player/')),summary.pageRequests.join())
  assert.ok(summary.embeds.every(e=>e.ok),'an embed did not play')
  assert.deepEqual(summary.audit.flatMap(a=>a.violations),[])
})()
