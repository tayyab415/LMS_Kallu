/** The class archive in a real browser: a teacher adds material, a student finds, opens and asks about it. */
const {chromium}=require('playwright-core')
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {ORBIT_URL:base,ORBIT_TEST_CODE:code,ORBIT_FIXTURES:fixtures,ORBIT_SCRATCH:scratch}=process.env
const patience=Number(process.env.ORBIT_TIMEOUT)
const executablePath=process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
if(!base||!code)throw Error('Run python3 tests/run_archive_ui.py')
const out='.local/archive-ui'
fs.mkdirSync(out,{recursive:true})
const audit=[], errors=[]
// A refusal a step is about to provoke, as "status path". Each entry excuses one response.
const provoked=new Set()
const step=name=>console.log('✓ '+name)
const fixture=name=>path.join(fixtures,name)

async function pageFor(context,width,height){
  const page=await context.newPage()
  await page.setViewportSize({width,height})
  page.setDefaultTimeout(patience||8000)
  page.on('pageerror',err=>errors.push(err.message))
  page.on('console',m=>{if(m.type()==='error' && !/Failed to load resource/.test(m.text()))errors.push('console: '+m.text())})
  page.on('request',req=>{if(!req.url().startsWith(base) && !req.url().startsWith('data:') && !req.url().startsWith('blob:'))errors.push('External request: '+req.url().split('?')[0])})
  page.on('response',res=>{
    if(res.status()<400)return
    if(!provoked.delete(res.status()+' '+new URL(res.url()).pathname.replace(/[a-f0-9]{16}/,':id')))errors.push(res.status()+' '+res.url())
  })
  await page.addInitScript({path:require.resolve('axe-core/axe.min.js')})
  return page
}
async function screen(page,name){
  await page.evaluate(()=>document.fonts.ready)
  // A resize settles over a frame or two.
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
  const wide=await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1?[]:[...document.querySelectorAll('body *')]
    .filter(n=>n.getBoundingClientRect().right>innerWidth+1).slice(0,8).map(n=>n.tagName+'.'+n.className+' '+Math.round(n.getBoundingClientRect().right)))
  assert.deepEqual(wide,[],name+' overflows horizontally')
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
const item=(page,title)=>page.locator('#items article').filter({has:page.locator('h3',{hasText:title})})
const status=(page,title)=>item(page,title).locator('.archive-status')

// Fills in the form that adds an item and sends it.
async function add(page,file,title,{course='sky',klass=null,captions=null}={}){
  await page.setInputFiles('#add [name=file]',file)
  await page.fill('#add [name=title]',title)
  await page.selectOption('#add [name=course]',course)
  if(klass)await page.selectOption('#add [name=session]',{label:klass})
  if(captions)await page.setInputFiles('#add [name=captions]',captions)
  await page.click('#add button[type=submit]')
}

async function teacher(context){
  const page=await pageFor(context,1320,900)
  // The student of this browser joins the course first, so the class has someone in it.
  await page.goto(base)
  await page.locator('h1').first().waitFor()
  await post(page,'reset',{confirm:true})
  await post(page,'path',{course:'sky'})
  provoked.add('403 /api/teacher/class')   // the page asks before the code is given
  await page.goto(base+'teacher')
  await page.fill('input[name=code]',code)
  await page.press('input[name=code]','Enter')
  await page.locator('nav a[href="#archive"]').waitFor()
  await post(page,'teacher/sessions',{title:'Briefing class',course:'sky',start:'2027-01-13T17:00',minutes:30,provider:'zoom'})
  await page.click('nav a[href="#archive"]')
  await page.locator('#add').waitFor()
  assert.match(await page.locator('#items').textContent(),/Nothing has been added yet/)
  assert.match(await page.locator('.archive-used').textContent(),/0 kB|1 kB/)
  await screen(page,'teacher-empty')
  step('The archive starts empty, with the form to add to it')

  // What the page checks before anything is sent.
  await page.click('#add button[type=submit]')
  assert.match(await page.locator('#add .errors').textContent(),/Choose a file/)
  await page.setInputFiles('#add [name=file]',{name:'tool.exe',mimeType:'application/octet-stream',buffer:Buffer.from('MZ')})
  await page.click('#add button[type=submit]')
  assert.match(await page.locator('#add .errors').textContent(),/Add a recording .* or a document/)
  await page.setInputFiles('#add [name=file]',path.join(scratch,'big.txt'))
  await page.click('#add button[type=submit]')
  assert.match(await page.locator('#add .errors').textContent(),/larger than this server takes/)
  assert.equal(await page.locator('#items article').count(),0)
  // A file that is not what its name says is refused by the server, and nothing is listed.
  provoked.add('400 /api/teacher/archive/:id/file')
  await add(page,path.join(scratch,'renamed.docx'),'Renamed')
  await page.locator('#add .errors [role=alert]').waitFor()
  assert.match(await page.locator('#add .errors').textContent(),/must be what its name says/)
  assert.equal(await page.locator('#items article').count(),0)
  step('A wrong type, an oversized file and a renamed file are refused, and nothing is kept')

  // A document: read into pages, and the teacher can see what was read.
  await page.setInputFiles('#add [name=file]',fixture('handout.pdf'))
  assert.equal(await page.inputValue('#add [name=title]'),'Renamed')   // a typed title is kept
  await page.fill('#add [name=title]','')
  await page.setInputFiles('#add [name=file]',[])
  await page.setInputFiles('#add [name=file]',fixture('handout.pdf'))
  assert.equal(await page.inputValue('#add [name=title]'),'handout')    // the file's name is a first title
  assert.ok(await page.locator('#add [name=captions]').isHidden())
  await add(page,fixture('handout.pdf'),'Visit handout',{klass:'Briefing class'})
  await status(page,'Visit handout').getByText('Searchable · 5 passages').waitFor()
  assert.match(await item(page,'Visit handout').textContent(),/The night sky · PDF · 4 pages · 43 kB/)
  assert.match(await item(page,'Visit handout').textContent(),/Filed under the class “Briefing class”/)
  await item(page,'Visit handout').locator('details.read summary').click()
  await item(page,'Visit handout').locator('.archive-parts li').first().waitFor()
  assert.equal(await item(page,'Visit handout').locator('.archive-parts li').count(),5)
  assert.match(await item(page,'Visit handout').locator('.archive-parts li').last().textContent(),/Page 4.*The pass mark is 70 percent\./s)
  step('A PDF is read page by page, and “What was read” shows the pages')

  // A recording with its captions file.
  await page.setInputFiles('#add [name=file]',fixture('class.mp4'))
  assert.ok(await page.locator('#add [name=captions]').isVisible())
  await add(page,fixture('class.mp4'),'Briefing class recording',{klass:'Briefing class',captions:fixture('class.vtt')})
  await status(page,'Briefing class recording').getByText('Searchable · 7 passages').waitFor()
  assert.match(await status(page,'Briefing class recording').textContent(),/Words from captions/)
  assert.match(await item(page,'Briefing class recording').textContent(),/Recording · 2 min 16 sec · 1\.4 MB/)
  step('A class recording uploads with its captions and is filed under its class')

  // A recording with no captions: it plays, and a transcript is offered with its minutes and price.
  await add(page,fixture('class.mp4'),'Second recording')
  const second=item(page,'Second recording')
  await second.getByText('Plays, but has no words yet').waitFor()
  assert.match(await second.locator('form.transcribe').textContent(),/2\.3 minutes, about ₹1\.11/)
  assert.match(await second.locator('form.transcribe').textContent(),/may still transcribe 10 minutes/)
  await screen(page,'teacher-items')
  // Captions that do not belong are refused in place.
  provoked.add('400 /api/teacher/archive/:id/captions')
  await second.locator('form.captions [name=file]').setInputFiles({name:'notes.vtt',mimeType:'text/vtt',buffer:Buffer.from('Just some notes.')})
  await second.locator('form.captions button').click()
  await second.locator('form.captions [role=alert]').waitFor()
  assert.match(await second.locator('form.captions .errors').textContent(),/not a captions file for this recording/)
  await second.locator('form.transcribe button').click()
  await item(page,'Second recording').getByText('Words from speech recognition').waitFor()
  assert.match(await status(page,'Second recording').textContent(),/Searchable · \d+ passages?/)
  await page.reload()
  await page.locator('#items article').first().waitFor()
  assert.match(await page.locator('#add').textContent(),/Recordings: MP4/)
  step('A recording without captions is transcribed on request, after the minutes and the price are shown')

  // A scan is kept and said to be unsearchable.
  await add(page,path.join(scratch,'scan.pdf'),'Scanned circular')
  await item(page,'Scanned circular').getByText('Opens, but has no text to search').waitFor()
  // Rename, move to another course and back, then delete with a second press.
  const scanned=item(page,'Scanned circular')
  await scanned.locator('details.filing summary').click()
  await scanned.locator('[name=title]').fill('Circular (scan)')
  await scanned.locator('.filing button[type=submit]').click()
  await item(page,'Circular (scan)').waitFor()
  await item(page,'Second recording').locator('[data-remove]').click()
  assert.match(await item(page,'Second recording').locator('[data-remove]').textContent(),/Delete for every student\?/)
  await item(page,'Second recording').locator('[data-remove]').click()
  await page.waitForFunction(()=>![...document.querySelectorAll('#items h3')].some(h=>h.textContent==='Second recording'))
  assert.equal(await page.locator('#items article').count(),3)
  step('A scan is kept as unsearchable. An item is renamed, and deleted after a second press')

  await page.click('[data-language=hi]')
  await page.locator('html[lang=hi] #add').waitFor()
  assert.match(await page.locator('h1').textContent(),/कक्षा संग्रह/)
  await screen(page,'teacher-hindi')
  await page.click('[data-language=en]')
  await page.locator('html[lang=en] #add').waitFor()
  await page.setViewportSize({width:390,height:844})
  await screen(page,'teacher-phone')
  step('The teacher’s archive reads in Hindi and fits a phone')
  await page.close()
}

const ask=async(page,words)=>{
  const before=await page.locator('.ask-turn').count()
  await page.fill('#ask-q',words)
  await page.press('#ask-q','Enter')
  const turn=page.locator('.ask-turn').nth(before)
  await turn.locator('.ask-a').locator('.ask-text,.ask-none,[role=alert],.helper').first().waitFor()
  await page.waitForFunction(()=>!document.querySelector('#ask-q').disabled)
  return turn
}

async function student(context){
  const page=await pageFor(context,1320,900)
  await page.goto(base)
  await page.locator('nav a[href="#archive"]').waitFor()
  // The class on the dashboard offers its recording and its handout.
  const row=page.locator('.live-classes li',{hasText:'Briefing class'})
  assert.equal(await row.locator('a[data-recording]').textContent().then(s=>s.trim()),'Watch the recording')
  assert.match(await row.textContent(),/Visit handout/)
  await screen(page,'dashboard')
  await page.click('nav a[href="#archive"]')
  await page.locator('.archive-course li').first().waitFor()
  assert.equal(await page.locator('.archive-course li').count(),3)
  assert.match(await page.locator('.archive-course').textContent(),/Briefing class recording.*Recording · 2 min 16 sec.*from the class “Briefing class”/s)
  assert.match(await page.locator('.archive-item',{hasText:'Circular (scan)'}).textContent(),/Not searchable/)
  await screen(page,'archive-list')
  step('The student sees the course’s recording, handout and scan, and the class links to them')

  // Search finds the page and the minute, and marks the words.
  await page.fill('.archive-search input','what is the pass mark')
  await page.press('.archive-search input','Enter')
  const hit=page.locator('.archive-hit').first()
  await hit.waitFor()
  assert.match(await hit.locator('b').first().textContent(),/Visit handout · Page 4/)
  assert.deepEqual(await hit.locator('mark').allTextContents().then(all=>[...new Set(all.map(s=>s.toLowerCase()))].sort()),['mark','marks','pass'])
  assert.match(await hit.locator('.archive-snippet').textContent(),/The pass mark is 70 percent\./)
  await screen(page,'archive-search')
  await page.fill('.archive-search input','which pigment does white light bleach')
  await page.press('.archive-search input','Enter')
  await page.locator('.archive-hit b',{hasText:'Briefing class recording · 0:14'}).waitFor()
  await page.fill('.archive-search input','quantum chromodynamics')
  await page.press('.archive-search input','Enter')
  await page.locator('.archive-empty',{hasText:'Nothing found'}).waitFor()
  await page.click('[data-clear]')
  await page.locator('.archive-course').waitFor()
  await page.fill('.archive-search input','pass mark')
  await page.press('.archive-search input','Enter')
  await page.locator('.archive-hit').first().click()
  step('Search finds a page of the handout and a minute of the recording, and says when it finds nothing')

  // The document opens at the page that was found.
  await page.locator('.archive-pages section').first().waitFor()
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 4 of 4')
  assert.equal(await page.locator('.archive-pages section').count(),4)
  assert.ok(await page.locator('[data-page="4"]').evaluate(n=>{const r=n.getBoundingClientRect();return r.top<innerHeight && r.bottom>0}))
  assert.match(await page.locator('[data-original]').getAttribute('href'),/\/archive\/[a-f0-9]{16}\/file#page=4$/)
  assert.equal(await page.locator('[data-original]').getAttribute('target'),'_blank')
  assert.ok(await page.locator('[data-turn="1"]').isDisabled())
  await page.click('[data-turn="-1"]')
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 3 of 4')
  await page.locator('.archive-lines button').first().click()
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 1 of 4')
  await page.fill('.archive-within input','phone night mode brightness')
  await page.press('.archive-within input','Enter')
  await page.locator('.archive-found button').first().waitFor()
  assert.match(await page.locator('.archive-found button').first().textContent(),/Page 2/)
  await page.locator('.archive-found button').first().click()
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 2 of 4')
  await screen(page,'document')
  step('The handout opens at the page found, turns page by page and is searched from inside')

  // Ask, beside the page.
  await page.click('#tab-ask')
  assert.equal(await page.locator('.ask-starter').count(),3)
  assert.equal(await page.locator('[data-ask-frame]').count(),0)
  let turn=await ask(page,'What does this page say?')
  assert.match(await turn.locator('.ask-source b').textContent(),/Visit handout · Page 2/)
  assert.match(await turn.locator('.ask-where').textContent(),/Document in the archive/)
  turn=await ask(page,'What is the pass mark?')
  assert.match(await turn.locator('blockquote').textContent(),/The pass mark is 70 percent\./)
  assert.match(await turn.locator('.ask-beyond').textContent(),/Beyond the course/)
  await turn.locator('[data-jump]').click()
  await page.waitForFunction(()=>document.querySelector('.archive-at')?.textContent==='Page 4 of 4')
  await screen(page,'document-ask')
  step('Asked beside a page, the tutor quotes the page and the link goes to it')

  // The recording, from the class on the dashboard.
  await page.goto(base+'#today')
  await page.locator('.live-classes a[data-recording]').click()
  const video=page.locator('.archive-stage video')
  await video.waitFor()
  await page.waitForFunction(()=>document.querySelector('.archive-stage video').readyState>=1)
  assert.equal(await page.locator('.archive-lines button').count(),7)
  assert.equal(await page.locator('track[kind=captions]').count(),1)
  assert.match(await page.locator('#pane-transcript .helper').textContent(),/captions your teacher attached/)
  await page.locator('.archive-lines button').nth(2).click()
  await page.waitForFunction(()=>Math.abs(document.querySelector('.archive-stage video').currentTime-37.5)<1.5)
  await page.waitForFunction(()=>document.querySelectorAll('.archive-lines [aria-current=true]').length===1)
  assert.match(await page.locator('.archive-lines [aria-current=true]').textContent(),/Second, star hopping/)
  await video.evaluate(v=>v.pause())
  await page.fill('.archive-within input','rhodopsin')
  await page.press('.archive-within input','Enter')
  await page.locator('.archive-found button').first().click()
  await page.waitForFunction(()=>Math.abs(document.querySelector('.archive-stage video').currentTime-14.8)<1.5)
  await video.evaluate(v=>v.pause())
  await screen(page,'recording')
  await page.click('#tab-ask')
  assert.equal(await page.locator('[data-ask-frame]').count(),1)
  turn=await ask(page,'Which pigment does white light bleach?')
  assert.match(await turn.locator('.ask-source b').textContent(),/Briefing class recording/)
  assert.match(await turn.locator('.ask-where').textContent(),/Class recording · 0:14 to 0:36/)
  await video.evaluate(v=>{v.currentTime=90})
  await turn.locator('[data-jump]').click()
  await page.waitForFunction(()=>Math.abs(document.querySelector('.archive-stage video').currentTime-14.8)<1.5)
  await video.evaluate(v=>v.pause())
  // A question about the frame on screen sends the frame.
  await page.click('[data-ask-frame]')
  await page.locator('.ask-attached img').waitFor()
  turn=await ask(page,'How do I work out magnification?')
  assert.match(await turn.locator('.ask-q img').getAttribute('alt'),/0:1[45]/)
  await screen(page,'recording-ask')
  step('The recording plays beside its transcript, a line or a search result seeks it, and Ask cites its minute')

  // From a lesson of the course, the same material answers, and the link opens the item on Ask.
  await page.goto(base+'#watch/phases')
  await page.waitForFunction(()=>document.querySelector('#film')?.readyState>=2)
  await page.click('#tab-ask')
  turn=await ask(page,'When does the bus leave, and does it wait?')
  assert.match(await turn.locator('blockquote').textContent(),/The bus leaves at 18:30 and does not wait\./)
  const link=turn.locator('a[data-ask-follow]')
  assert.match(await link.textContent(),/Open Visit handout at Page 1/)
  await screen(page,'lesson-ask')
  await link.click()
  await page.locator('.archive-pages section').first().waitFor()
  await page.waitForFunction(()=>!document.querySelector('#pane-ask').hidden)
  assert.match(await page.locator('.ask-turn').last().textContent(),/The bus leaves at 18:30/)
  turn=await ask(page,'What is the capital of France?')
  assert.match(await turn.locator('.ask-none').textContent(),/not about this course|outside/i)
  step('From a lesson the handout is quoted with its page, and its link opens the handout with the conversation kept')

  // A scan opens with its plain note. An item that is gone says so.
  await page.goto(base+'#archive')
  await page.locator('.archive-item',{hasText:'Circular (scan)'}).click()
  await page.locator('.archive-plain').waitFor()
  assert.match(await page.locator('.archive-plain').textContent(),/no text that can be read/)
  provoked.add('404 /api/archive/:id')
  await page.goto(base+'#archive/0000000000000000')
  await page.locator('h1',{hasText:'This item can’t be opened'}).waitFor()
  step('A scan opens with a note that it cannot be searched, and a missing item says so')

  // Hindi, and a phone.
  await post(page,'language',{lang:'hi'})
  await page.goto(base+'#archive')
  await page.reload()
  await page.locator('html[lang=hi] .archive-course li').first().waitFor()
  assert.match(await page.locator('h1').textContent(),/संग्रह/)
  await page.fill('.archive-search input','दूरबीन सूरज की ओर')
  await page.press('.archive-search input','Enter')
  await page.locator('.archive-hit b',{hasText:'1:46'}).waitFor()
  await screen(page,'archive-hindi')
  await page.locator('.archive-hit').first().click()
  await page.locator('.archive-stage video').waitFor()
  await page.setViewportSize({width:390,height:844})
  await screen(page,'recording-phone-hindi')
  await post(page,'language',{lang:'en'})
  await page.goto(base+'#archive')
  await page.reload()
  await page.locator('.archive-item',{hasText:'Visit handout'}).click()
  await page.locator('.archive-pages section').first().waitFor()
  for(const control of await page.locator('.archive-view button:visible,.archive-view a:visible').all()){
    const box=await control.boundingBox()
    assert.ok(box.height>=44 || box.width>=44,'touch target: '+await control.textContent())
  }
  await screen(page,'document-phone')
  step('The archive reads in Hindi, finds Hindi speech in the recording, and fits a phone')
  await page.close()
}

async function stranger(browser){
  // Another browser is another class: it sees none of this, by the list, by search or by address.
  const context=await browser.newContext({reducedMotion:'reduce'})
  const page=await pageFor(context,1320,900)
  try{
    await page.goto(base)
    await page.locator('h1').first().waitFor()
    await post(page,'reset',{confirm:true})
    await post(page,'path',{course:'sky'})
    await page.goto(base+'#archive')
    await page.reload()
    await page.locator('.archive-empty').waitFor()
    assert.match(await page.locator('.archive-empty').textContent(),/Nothing in your archive yet/)
    await page.fill('.archive-search input','pass mark')
    await page.press('.archive-search input','Enter')
    await page.locator('.archive-hits .archive-empty').waitFor()
    await screen(page,'archive-empty')
    step('A student of another class sees an empty archive and finds nothing in it')
  }finally{await context.close()}
}

;(async()=>{
  const browser=await chromium.launch({...(fs.existsSync(executablePath)?{executablePath}:{}),headless:true,
    args:['--autoplay-policy=no-user-gesture-required']})
  try{
    const context=await browser.newContext({reducedMotion:'reduce'})
    await teacher(context)
    const ids=await (await context.request.get(base+'api/archive')).json()
    // An uploaded file is served as itself, and can never run as a page of this app.
    const file=await context.request.get(base+'archive/'+ids.items.find(i=>i.ext==='pdf'&&i.searchable).id+'/file')
    assert.equal(file.headers()['content-type'],'application/pdf')
    assert.equal(file.headers()['x-content-type-options'],'nosniff')
    await student(context)
    await context.close()
    await stranger(browser)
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
