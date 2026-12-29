/** Works the class archive in a real browser against the real service and keeps what a trainer and a trainee saw. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const path=require('node:path')
const {execFileSync}=require('node:child_process')
const base=process.env.ORBIT_URL, fixtures=process.env.ORBIT_FIXTURES, code=process.env.ORBIT_TEST_CODE
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base)throw Error('Run python -m evals.archive.evidence')
const out='reports/evidence/archive'
fs.mkdirSync(out,{recursive:true})
const said=[]
const fixture=name=>path.join(fixtures,name)
const post=(page,route,payload)=>page.evaluate(async([route,payload])=>{
  const r=await fetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
  return r.json()
},[route,payload])
const pause=(page,ms)=>page.waitForTimeout(ms)
const shot=async(page,name)=>{await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:`${out}/${name}.png`,animations:'disabled'})}
const item=(page,title)=>page.locator('#items article').filter({has:page.locator('h3',{hasText:title})})

async function add(page,file,title,klass){
  await page.setInputFiles('#add [name=file]',fixture(file))
  await page.fill('#add [name=title]',title)
  await page.selectOption('#add [name=course]','sky')
  if(klass)await page.selectOption('#add [name=session]',{label:klass})
  await pause(page,500)
  await page.click('#add button[type=submit]')
  await item(page,title).waitFor({timeout:60000})
}
async function search(page,words){
  await page.fill('.archive-search input','')
  await page.locator('.archive-search input').pressSequentially(words,{delay:16})
  await page.press('.archive-search input','Enter')
  await page.locator('.archive-hit').first().waitFor({timeout:30000})
  await pause(page,1200)
  const hits=await page.locator('.archive-hit').evaluateAll(all=>all.slice(0,3).map(a=>({where:a.querySelector('b').textContent,note:a.querySelector('small').textContent,
    marked:[...a.querySelectorAll('mark')].map(m=>m.textContent)})))
  said.push({label:'search',question:words,hits})
}
// Types the question as a person would, sends it and waits for the answer to be on the page.
async function ask(page,label,words){
  const before=await page.locator('.ask-turn').count()
  const started=Date.now()
  await page.locator('#ask-q').pressSequentially(words,{delay:14})
  await page.press('#ask-q','Enter')
  const turn=page.locator('.ask-turn').nth(before)
  await turn.locator('.ask-a').locator('.ask-text,.ask-none,.ask-check,[role=alert]').first().waitFor({timeout:60000})
  await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
  said.push({label,question:words,seconds:+((Date.now()-started)/1000).toFixed(1),answer:(await turn.locator('.ask-a').innerText()).trim()})
  await turn.scrollIntoViewIfNeeded()
  await pause(page,1500)
  return turn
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
  const browser=await chromium.launch({executablePath,headless:true,args:['--autoplay-policy=no-user-gesture-required']})
  const context=await browser.newContext({viewport:{width:1320,height:860},deviceScaleFactor:1})
  const page=await context.newPage()
  page.setDefaultTimeout(30000)
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  const frames=path.join(process.env.ORBIT_VIDEO,'frames')
  fs.mkdirSync(frames)

  // The trainee of this browser joins the course, so the class has someone in it.
  await page.goto(base)
  await page.locator('h1').first().waitFor()
  await post(page,'path',{course:'sky'})
  await page.goto(base+'teacher')
  await page.fill('input[name=code]',code)
  await page.press('input[name=code]','Enter')
  await page.locator('nav a[href="#archive"]').waitFor()
  await post(page,'teacher/sessions',{title:'Briefing class',course:'sky',start:'2026-12-28T17:00',minutes:30,provider:'zoom'})
  await page.click('nav a[href="#archive"]')
  await page.locator('#add').waitFor()
  const stop=await record(page,frames)
  await pause(page,1200)

  // The trainer adds a handout. It is read into pages.
  await add(page,'handout.pdf','Visit handout','Briefing class')
  await item(page,'Visit handout').getByText(/Searchable · 5 passages/).first().waitFor({timeout:60000})
  await item(page,'Visit handout').locator('details.read summary').click()
  await item(page,'Visit handout').locator('.archive-parts li').first().waitFor()
  await item(page,'Visit handout').scrollIntoViewIfNeeded()
  await pause(page,1500)
  await shot(page,'trainer-handout-read')
  await item(page,'Visit handout').locator('details.read summary').click()

  // A recording with no captions: the page says what a transcript costs before anything is spent.
  await page.locator('#add').scrollIntoViewIfNeeded()
  await add(page,'class.mp4','Briefing class recording','Briefing class')
  const recording=item(page,'Briefing class recording')
  await recording.getByText('Plays, but has no words yet').first().waitFor({timeout:60000})
  await recording.scrollIntoViewIfNeeded()
  await pause(page,1500)
  await shot(page,'trainer-transcript-offer')
  const started=Date.now()
  await recording.locator('form.transcribe button').click()
  await recording.getByText('Words from speech recognition').first().waitFor({timeout:180000})
  said.push({label:'transcription',seconds:+((Date.now()-started)/1000).toFixed(1),status:(await recording.locator('.archive-status').innerText()).trim()})
  await recording.locator('details.read summary').click()
  await recording.locator('.archive-parts li').first().waitFor()
  await recording.scrollIntoViewIfNeeded()
  await pause(page,2000)
  await shot(page,'trainer-transcribed')
  said.push({label:'transcript',passages:await recording.locator('.archive-parts li').allInnerTexts()})
  await recording.locator('details.read summary').click()

  // The rest of the class material: a Hindi circular, notes and slides.
  for(const [file,title] of [['circular-hi.pdf','यात्रा और सुरक्षा निर्देश'],['notes.docx','Glossary and formulas'],['deck.pptx','Briefing slides']]){
    await page.locator('#add').scrollIntoViewIfNeeded()
    await add(page,file,title)
    await item(page,title).getByText(/Searchable · \d+ passages?/).first().waitFor({timeout:60000})
  }
  await page.evaluate(()=>scrollTo(0,0))
  await page.locator('#items').scrollIntoViewIfNeeded()
  await pause(page,1500)
  await shot(page,'trainer-archive')

  // The trainee's side. The passages get their vectors in the background: wait until a reworded question finds its page.
  await page.goto(base)
  await page.locator('.live-classes li',{hasText:'Briefing class'}).waitFor()
  await pause(page,1500)
  await shot(page,'trainee-dashboard')
  await page.click('nav a[href="#archive"]')
  await page.locator('.archive-course li').first().waitFor()
  await pause(page,1500)
  await shot(page,'trainee-archive')
  for(let tries=0;tries<90;tries++){
    const found=await post(page,'archive/find',{q:'What score do I need to clear the exam?'})
    if(found.hits?.some(h=>h.item.title==='Visit handout' && h.place===4) && tries>2)break
    await pause(page,2000)
  }
  await search(page,'pass mark')
  await shot(page,'search-by-words')
  await search(page,'What score do I need to clear the exam?')
  await shot(page,'search-by-meaning')
  await search(page,'पास होने के लिए कितने अंक चाहिए?')
  await shot(page,'search-hindi-question-english-page')
  await search(page,'Is dinner provided, and is it vegetarian?')
  await shot(page,'search-english-question-hindi-page')

  // A found page opens at that page. The tutor answers beside it and cites the page.
  await search(page,'pass mark')
  await page.locator('.archive-hit',{hasText:'Visit handout · Page 4'}).first().click()
  await page.locator('.archive-pages section').first().waitFor()
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 4 of 4')
  await pause(page,1800)
  await shot(page,'document-at-page')
  await page.click('#tab-ask')
  let turn=await ask(page,'handout','How is the practical test marked, and what happens if I fail?')
  await shot(page,'ask-cites-the-page')
  turn=await ask(page,'across languages','How high is the observing deck, and what do we do if it rains?')
  await shot(page,'ask-english-from-a-hindi-circular')
  turn=await ask(page,'not in the archive','What is the Wi-Fi password at the observatory?')
  await shot(page,'ask-not-in-the-material')

  // The class recording, from the dashboard: its transcript came from speech.
  await page.goto(base+'#today')
  await page.locator('.live-classes a[data-recording]').click()
  const video=page.locator('.archive-stage video')
  await video.waitFor()
  await page.waitForFunction(()=>document.querySelector('.archive-stage video').readyState>=1)
  await page.locator('.archive-lines button').nth(2).click()
  await pause(page,3500)
  await video.evaluate(v=>v.pause())
  await page.fill('.archive-within input','rhodopsin')
  await page.press('.archive-within input','Enter')
  await page.locator('.archive-found button').first().waitFor()
  await pause(page,1200)
  await shot(page,'recording-search-inside')
  await page.locator('.archive-found button').first().click()
  await pause(page,2500)
  await video.evaluate(v=>v.pause())
  await page.click('#tab-ask')
  turn=await ask(page,'recording','Which star do I reach by following Orion\'s Belt down and to the left?')
  await shot(page,'ask-cites-the-minute')
  await video.evaluate(v=>{v.currentTime=100})
  await turn.locator('[data-jump]').first().click()
  await pause(page,2500)
  await video.evaluate(v=>v.pause())
  said.push({label:'jump',seconds_into_the_recording:+(await video.evaluate(v=>v.currentTime)).toFixed(1)})
  turn=await ask(page,'hindi','दूरबीन को किस ओर कभी नहीं घुमाना चाहिए?')
  await shot(page,'ask-hindi-from-the-recording')
  turn=await ask(page,'roman hindi','deck par red torch kyu use karte hain?')
  await shot(page,'ask-roman-hindi')
  await pause(page,1500)

  await stop(`${out}/archive.mp4`)
  fs.writeFileSync(`${out}/answers.json`,JSON.stringify(said,null,1)+'\n')
  await browser.close()
  if(errors.length){console.error(errors);process.exit(1)}
  console.log('Saved',fs.readdirSync(out).length,'files to',out)
})().catch(err=>{console.error(err);process.exit(1)})
