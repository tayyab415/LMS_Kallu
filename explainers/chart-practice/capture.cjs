// Record a silent, captioned walkthrough from an isolated local browser profile.
const {chromium}=require('playwright-core')
const {execFileSync}=require('node:child_process')
const fs=require('node:fs')
const dir=__dirname
const tmp='.local/chart-walkthrough'
const local='http://localhost:8776/'
fs.mkdirSync(tmp,{recursive:true})
async function record() {
  const browser=await chromium.launch({executablePath:process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'})
  try {
    const p=await browser.newPage({viewport:{width:940,height:820},reducedMotion:'reduce'})
    p.setDefaultTimeout(6500)
    await p.goto(local+'#course/data')
    await p.click('[data-join-charts]')
    await p.waitForSelector('.chart-grid')
    await p.evaluate(()=>document.fonts.ready)
    const shots=[], subtitles=[]
    let t=0
    const time=n=>'00:00:'+String(Math.floor(Math.round(n*1000)/1000)).padStart(2,'0')+','+String(Math.round(n*1000)%1000).padStart(3,'0')
    async function shot(caption,duration,target,offset=20) {
      await p.evaluate(({caption,target,offset})=>{
        if (target) scrollTo(0,document.querySelector(target).getBoundingClientRect().top+scrollY-offset)
        let bar=document.getElementById('narration')
        if(!bar) {
          bar=document.createElement('div')
          bar.id='narration'
          document.body.append(bar)
          bar.style.cssText='position:fixed;inset:auto 0 0;z-index:9000;background:#101933;color:white;text-align:center;font-size:26px;font-weight:550;line-height:1.3;padding:21px 35px;min-height:108px;display:grid;place-content:center'
          document.body.style.paddingBottom='180px'
        }
        bar.textContent=caption
      },{caption,target,offset})
      await p.mouse.move(2,2)
      const file='frame-'+shots.length+'.png'
      await p.screenshot({path:tmp+'/'+file,animations:'disabled'})
      shots.push("file '"+file+"'\nduration "+duration)
      const prev=subtitles.at(-1)
      if(prev?.caption===caption) prev.end=t+duration
      else subtitles.push({caption,start:t,end:t+duration})
      t+=duration
    }
    await shot('The brief is an AI-based LMS. Can a course change what you practise after you answer?',5)
    await p.click('.chart-grid a[href="#charts/experiment"]')
    await p.waitForSelector('#axis-start')
    await shot('Sales rose from 90 items to 100. Can you make May’s bar look twice as long?',5,'.chart-prompt',42)
    for(let n=4;n<=80;n+=4){
      await p.fill('#axis-start',String(n))
      await shot('Move the starting line. The sales figures stay the same.',.2,'.chart-prompt',42)
    }
    await p.check('[name=interpretation][value="1"]')
    await shot('At 80, one bar is twice as long. Sales only rose by ten items.',4.8,'.chart-prompt',42)
    await p.click('[data-hint]')
    await p.waitForSelector('[data-assist][role=status]')
    await p.click('button[type=submit]')
    await p.waitForSelector('[data-result] h2')
    await shot('I used a hint. The record keeps that detail with my answer.',4.6,'[data-result]',280)
    await p.click('[data-result] a')
    await p.fill('#seconds','30')
    await p.click('.chart-budget button')
    await p.waitForSelector('.chart-route a[href="#charts/experiment"]')
    await shot('With 30 seconds available, Orbit offers another chart to try.',4.6,'.chart-layout',85)
    await p.click('.chart-grid a[href="#charts/mission"]')
    await p.click('.mission-controls button:nth-child(2)')
    await shot('Now try a different decision. Which centre improved its completion rate more?',5,'.chart-prompt',36)
    await p.check('[name=action][value="0"]')
    await p.check('[name=reason][value="1"]')
    await p.click('button[type=submit]')
    await p.waitForSelector('[data-result] h2')
    await shot('Pune gained 20 points. Surat gained ten. Both the decision and the reason count.',5,'[data-result]',320)
    await shot('These checks verify how Orbit scores the task. We still need learners to test what they remember.',5,'[data-result]',320)
    fs.writeFileSync(dir+'/charts.srt',subtitles.map(({caption,start,end},i)=>[i+1,time(start)+' --> '+time(end),caption,''].join('\n')).join('\n'))
    fs.writeFileSync(tmp+'/list.txt',shots.join('\n')+'\n'+shots.at(-1).split('\n')[0]+'\n')
    execFileSync('ffmpeg',['-v','error','-y','-f','concat','-safe','0','-i',tmp+'/list.txt','-t',t.toFixed(2),'-vf','fps=25','-c:v','libx264','-threads','2','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','faststart',dir+'/charts.mp4'])
  } finally {await browser.close()}
}
record().catch(e=>{console.error(e);process.exitCode=1})
