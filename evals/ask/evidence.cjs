/** Works Ask in a real browser against the real service and keeps what a learner saw and heard. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const path=require('node:path')
const {execFileSync}=require('node:child_process')
const base=process.env.ORBIT_URL
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base)throw Error('Run python -m evals.ask.evidence')
const out='reports/evidence/ask'
fs.mkdirSync(out,{recursive:true})
const said=[]
const post=(page,route,payload)=>page.evaluate(async([route,payload])=>{
  const r=await fetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
  return r.json()
},[route,payload])
const turns=page=>page.locator('.ask-turn')
const pause=(page,ms)=>page.waitForTimeout(ms)
const shot=async(page,name)=>{await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:`${out}/${name}.png`,animations:'disabled'})}

async function open(page,lesson,courses,lang='en'){
  await page.goto(base)
  await page.locator('h1').first().waitFor()
  for(const course of courses)await post(page,'path',{course,budget:null})
  await post(page,'language',{lang})
  await page.goto(base+'#watch/'+lesson)
  await page.reload()
  await page.locator('#tab-ask').waitFor()
  await page.click('#tab-ask')
  await page.locator('#pane-ask .ask-form').waitFor()
}
// Types the question as a person would, sends it and waits for the answer to be on the page.
async function ask(page,label,words,{typed=true}={}){
  const before=await turns(page).count()
  const started=Date.now()
  if(typed)await page.locator('#ask-q').pressSequentially(words,{delay:14}); else await page.fill('#ask-q',words)
  await page.press('#ask-q','Enter')
  const turn=turns(page).nth(before)
  await turn.locator('.ask-a').locator('.ask-text,.ask-none,.ask-check,[role=alert]').first().waitFor({timeout:60000})
  await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
  said.push({label,question:words,seconds:+((Date.now()-started)/1000).toFixed(1),answer:(await turn.locator('.ask-a').innerText()).trim()})
  return turn
}
async function more(page,label,kind){
  const before=await turns(page).count()
  await page.locator(`[data-ask-more="${kind}"]`).click()
  const turn=turns(page).nth(before)
  await turn.locator('.ask-a').locator('.ask-text,.ask-none,.ask-check,[role=alert]').first().waitFor({timeout:60000})
  await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
  said.push({label,question:(await turn.locator('.ask-q').innerText().catch(()=>kind)).trim(),answer:(await turn.locator('.ask-a').innerText()).trim()})
  return turn
}
// Presses Listen on an answer, keeps the first clip the learner hears and lets some of it play.
async function listen(page,turn,name,ms=3500){
  const made=page.waitForResponse(r=>r.url().endsWith('/api/speak'),{timeout:90000})
  await turn.locator('[data-ask-listen]').click()
  const reply=await (await made).json()
  const clip=await page.context().request.get(new URL(reply.src,base).href)
  fs.writeFileSync(`${out}/${name}.mp3`,await clip.body())
  await page.waitForFunction(()=>[...document.querySelectorAll('[data-ask-listen]')].some(b=>b.getAttribute('aria-pressed')==='true'),null,{timeout:30000})
  await pause(page,ms)
  return reply.pieces
}

// Records the page as the frames Chrome paints, each held for as long as it stayed on screen.
async function record(page,folder){
  const client=await page.context().newCDPSession(page), frames=[]
  client.on('Page.screencastFrame',frame=>{
    const file=path.join(folder,`frame${String(frames.length).padStart(5,'0')}.jpg`)
    fs.writeFileSync(file,Buffer.from(frame.data,'base64'))
    frames.push([file,frame.metadata.timestamp])
    client.send('Page.screencastFrameAck',{sessionId:frame.sessionId}).catch(()=>{})
  })
  await client.send('Page.startScreencast',{format:'jpeg',quality:80,everyNthFrame:2})
  return async file=>{
    await client.send('Page.stopScreencast')
    const list=frames.map(([name,at],i)=>`file '${name}'\nduration ${Math.min(Math.max((frames[i+1]?.[1] ?? at+1.5)-at,.04),4).toFixed(3)}`).join('\n')
    fs.writeFileSync(path.join(folder,'frames.txt'),list+`\nfile '${frames.at(-1)[0]}'\n`)
    execFileSync('ffmpeg',['-v','error','-nostdin','-y','-f','concat','-safe','0','-i',path.join(folder,'frames.txt'),'-vf','fps=12,scale=1320:860:flags=lanczos',
      '-c:v','libx264','-crf','30','-preset','slow','-pix_fmt','yuv420p','-movflags','+faststart','-an',file])
  }
}

;(async()=>{
  const browser=await chromium.launch({executablePath,headless:true,args:['--autoplay-policy=no-user-gesture-required','--mute-audio']})
  try{
    // A film lesson: an answer with its sources, its voice, then a question put to the learner and marked.
    let context=await browser.newContext({viewport:{width:1320,height:860},reducedMotion:'reduce'})
    let page=await context.newPage()
    page.setDefaultTimeout(30000)
    const film=await record(page,process.env.ORBIT_VIDEO)
    await open(page,'phases',['sky','laplace'])
    await pause(page,1200)
    await shot(page,'01-ask-open')
    let turn=await ask(page,'film','Why does the Moon look different across the month, if the Sun always lights half of it?')
    await pause(page,1500)
    await shot(page,'02-film-answer')
    const pieces=await listen(page,turn,'listen-english')
    await shot(page,'03-listening')
    await turn.locator('[data-ask-listen]').click()
    turn=await more(page,'test me','test')
    await pause(page,1200)
    turn=await ask(page,'marked','The Moon shrinks because Earth\'s shadow covers part of it.')
    await pause(page,1500)
    await shot(page,'04-test-and-marking')

    // A lecture: a derivation with each step, then the learner's own handwritten working.
    await page.goto(base+'#watch/lt-shift')
    await page.reload()
    await page.locator('#tab-ask').waitFor()
    await page.click('#tab-ask')
    await page.locator('#pane-ask .ask-form').waitFor()
    turn=await ask(page,'worked','Compute L{e^(-3t) cos 2t} and show each step.')
    await pause(page,1500)
    await shot(page,'05-worked-derivation')
    await page.setInputFiles('#pane-ask input[type=file]','evals/ask/pictures/working.png')
    await page.locator('.ask-attached img').waitFor()
    turn=await ask(page,'picture','Here is my working. Is it right?')
    await pause(page,1500)
    await shot(page,'06-picture-of-working')
    await listen(page,turn,'listen-formula',4500)
    await turn.locator('[data-ask-listen]').click()
    turn=await ask(page,'roman hindi','First shifting rule kya kehta hai? Ek example ke saath samjhao.')
    await pause(page,1500)
    await shot(page,'07-roman-hindi')
    turn=await ask(page,'outside','Who won the 2011 cricket world cup?')
    await pause(page,2000)
    await shot(page,'08-outside-the-course')
    await film(`${out}/ask-real-service.mp4`)
    await context.close()

    // Hindi, on a desktop and on a phone.
    for(const [name,width,height,touch] of [['09-hindi',1320,860,false],['10-hindi-phone',390,844,true]]){
      context=await browser.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,reducedMotion:'reduce'})
      page=await context.newPage()
      page.setDefaultTimeout(30000)
      await open(page,'phases',['sky'],'hi')
      turn=await ask(page,name,'चाँद का आकार हर रात बदलता हुआ क्यों दिखता है?',{typed:false})
      if(!touch)await listen(page,turn,'listen-hindi',2500)
      await shot(page,name)
      await context.close()
    }
    fs.writeFileSync(`${out}/answers.json`,JSON.stringify({pieces,said},null,1)+'\n')
    console.log(said.map(s=>`${s.label}: ${s.seconds ?? '-'} s, ${s.answer.length} characters`).join('\n'))
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
