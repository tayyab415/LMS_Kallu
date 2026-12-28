// The lecture wrapper against a stand-in for YouTube's player. No network, no browser.
// Run: node tests/lecture_player.mjs
import assert from 'node:assert/strict'
import {copyFileSync, mkdtempSync, rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const sleep=ms=>new Promise(r=>setTimeout(r,ms))
const net={mode:'ok', scripts:[], frames:[]}

// The few page objects the wrapper touches.
globalThis.location={origin:'http://127.0.0.1:8765'}
globalThis.document={
  createElement:tag=>({tag, remove(){this.removed=true}}),
  head:{append(script){
    net.scripts.push(script.src)
    setTimeout(()=>{
      if(net.mode==='offline')script.onerror()
      else if(net.mode==='ok'){window.YT=YT;window.onYouTubeIframeAPIReady()}
      // 'silent': the script arrives and the player never answers
    },5)
  }},
}
globalThis.window=globalThis

// A player whose clock runs in real time while it is playing, like the real one.
const UNSTARTED=-1, ENDED=0, PLAYING=1, PAUSED=2, CUED=5
const players=[]
const YT={PlayerState:{UNSTARTED,ENDED,PLAYING,PAUSED,BUFFERING:3,CUED},Player:class {
  constructor(frame,{events}) {
    Object.assign(this,{frame,events,state:CUED,time:0,rate:1,since:0,calls:[],length:591,volume:100})
    players.push(this)
    if(net.mode==='ok')setTimeout(()=>events.onReady({target:this}),5)
  }
  now() { return this.state===PLAYING?Math.min(this.length,this.time+(performance.now()-this.since)/1000*this.rate):this.time }
  set(state) {
    this.time=this.now(); this.since=performance.now(); this.state=state
    setTimeout(()=>this.events.onStateChange({data:state}),3)
  }
  getCurrentTime() { return this.now() }
  getPlayerState() { return this.state }
  getPlaybackRate() { return this.rate }
  setPlaybackRate(r) { this.time=this.now(); this.since=performance.now(); this.rate=r; this.calls.push('rate '+r) }
  setVolume(v) { this.volume=v }
  mute() { this.muted=true }
  unMute() { this.muted=false }
  seekTo(t) {
    this.calls.push('seek '+t)
    const start=this.state!==PAUSED && this.state!==PLAYING   // a seek starts a player that has not played
    this.time=t; this.since=performance.now()
    if(start)this.set(PLAYING)
  }
  playVideo() { this.calls.push('play'); if(this.state!==PLAYING)this.set(PLAYING) }
  pauseVideo() { this.calls.push('pause'); if(this.state===PLAYING)this.set(PAUSED) }
  loadModule(name) { this.calls.push('load '+name) }
  unloadModule(name) { this.calls.push('unload '+name) }
  destroy() { this.destroyed=true }
  finish() { this.time=this.length; this.state=ENDED; this.events.onStateChange({data:ENDED}) }
  fail(code) { this.events.onError({data:code}) }
}}

const dir=mkdtempSync(join(tmpdir(),'orbit-lecture-'))
copyFileSync(new URL('../web/youtube.js',import.meta.url),join(dir,'youtube.mjs'))
const {LectureVideo, watchUrl}=await import(pathToFileURL(join(dir,'youtube.mjs')))
rmSync(dir,{recursive:true})

const holder={replaceChildren(node){this.frame=node}}
const ranges=v=>Array.from({length:v.played.length},(_,i)=>[v.played.start(i),v.played.end(i)])
const total=v=>ranges(v).reduce((n,[a,b])=>n+b-a,0)
function make(options={}) {
  const seen=[]
  const video=new LectureVideo(holder,{video:'fNk_zzaMoSs',length:591,title:'Vectors',...options})
  for(const name of ['loadedmetadata','play','pause','ended','timeupdate','seeked','error','volumechange'])
    video.addEventListener(name,()=>seen.push(name))
  return {video,seen,count:name=>seen.filter(n=>n===name).length}
}

// Links open the creator's own page at the right second.
assert.equal(watchUrl('fNk_zzaMoSs'),'https://www.youtube.com/watch?v=fNk_zzaMoSs')
assert.equal(watchUrl('fNk_zzaMoSs',172.9),'https://www.youtube.com/watch?v=fNk_zzaMoSs&t=172s')

// 1. The official embed, on the no-cookie host, with a referrer and without its own controls.
{
  const {video,seen}=make()
  const frame=holder.frame
  const url=new URL(frame.src)
  assert.equal(url.origin+url.pathname,'https://www.youtube-nocookie.com/embed/fNk_zzaMoSs')
  assert.deepEqual(Object.fromEntries(url.searchParams),{enablejsapi:'1',origin:'http://127.0.0.1:8765',controls:'0',
    disablekb:'1',fs:'0',rel:'0',playsinline:'1',iv_load_policy:'3'})
  assert.equal(frame.referrerPolicy,'strict-origin-when-cross-origin')
  assert.equal(frame.tabIndex,-1)
  assert.equal(video.readyState,0)
  assert.equal(video.paused,true)
  await sleep(40)
  assert.deepEqual(net.scripts,['https://www.youtube.com/iframe_api'])
  assert.deepEqual(seen,['loadedmetadata'])
  assert.equal(video.readyState,4)
  assert.equal(video.duration,591)
  const player=players.at(-1)

  // 2. Choosing a place before the first play does not start the player.
  video.currentTime=500
  await sleep(20)
  assert.equal(video.currentTime,500)
  assert.deepEqual(player.calls,[])
  assert.equal(video.played.length,0)

  // 3. Play starts there. Real playback becomes one played stretch of about the same length.
  await video.play()
  assert.deepEqual(player.calls,['seek 500','play'])
  await sleep(1300)
  assert.equal(video.paused,false)
  assert.ok(seen.includes('play') && seen.includes('timeupdate'))
  video.pause()
  assert.equal(video.paused,true)            // at once, like a film
  await sleep(30)
  assert.equal(player.state,PAUSED)
  let [[a,b]]=ranges(video)
  assert.ok(a>=500 && a<500.6 && b>500.8 && b<501.6,`first stretch ${a}–${b}`)
  const first=total(video)

  // 4. A seek while paused moves the pause point and adds nothing.
  video.currentTime=591
  await sleep(300)
  assert.equal(Math.round(video.currentTime),591)
  assert.equal(total(video),first)
  assert.ok(seen.includes('seeked'))

  // 5. A seek while playing breaks the stretch. The skipped part is never counted.
  video.currentTime=100
  await video.play()
  await sleep(700)
  video.currentTime=400
  await sleep(700)
  video.pause()
  await sleep(30)
  const all=ranges(video)
  assert.equal(all.length,3,JSON.stringify(all))
  assert.ok(all.every(([s,e])=>e-s<1.2),JSON.stringify(all))
  assert.ok(all.some(([s])=>s>=100 && s<101) && all.some(([s])=>s>=400 && s<401))
  assert.ok(total(video)<3.6,'about 2.7 s were really played, got '+total(video))

  // 6. A clock that jumps by itself is treated as a seek.
  await video.play()
  await sleep(600)
  player.time+=120
  await sleep(600)
  video.pause()
  await sleep(30)
  assert.ok(ranges(video).every(([s,e])=>e-s<1.2),JSON.stringify(ranges(video)))

  // 7. Double speed earns two seconds a second, and no more.
  const before=total(video)
  video.playbackRate=2
  assert.equal(video.playbackRate,2)
  video.currentTime=200
  await video.play()
  await sleep(1000)
  video.pause()
  await sleep(30)
  const gained=total(video)-before
  assert.ok(gained>1.2 && gained<2.7,'gained '+gained)
  video.playbackRate=1

  // 8. Volume and mute reach the player and tell the controls.
  video.volume=.4
  video.muted=true
  assert.equal(player.volume,40)
  assert.equal(player.muted,true)
  assert.equal(video.volume,.4)
  assert.ok(seen.includes('volumechange'))

  // 9. The end pauses first, then ends, as a film does.
  await video.play()
  await sleep(300)
  seen.length=0
  player.finish()
  assert.equal(video.ended,true)
  assert.equal(video.paused,true)
  assert.deepEqual(seen.filter(n=>n==='pause'||n==='ended'),['pause','ended'])
  assert.equal(video.currentTime,591)

  // 10. Captions are asked of the creator's own tracks.
  video.setCaptions(true)
  video.setCaptions(false)
  assert.deepEqual(player.calls.slice(-2),['load captions','unload captions'])

  video.destroy()
  assert.equal(player.destroyed,true)
  assert.equal(frame.removed,true)
}

// 11. A refused embed (owner turned embedding off) reports an error. No stretch is counted.
{
  const {video,seen}=make()
  await sleep(40)
  players.at(-1).fail(150)
  assert.deepEqual(seen,['loadedmetadata','error'])
  assert.deepEqual(video.error,{code:'youtube-150'})
  assert.equal(video.readyState,0)
  assert.equal(video.played.length,0)
  await assert.rejects(video.play(),{name:'AbortError'})
  // Try again builds a new frame and recovers.
  video.load()
  assert.equal(video.error,null)
  await sleep(40)
  assert.equal(video.readyState,4)
  video.destroy()
}

// 12. A player that never answers gives up after its wait.
{
  net.mode='silent'
  const {video,seen}=make({patience:150})
  await sleep(100)
  assert.deepEqual(seen,[])
  await sleep(120)
  assert.deepEqual(seen,['error'])
  assert.deepEqual(video.error,{code:'timeout'})
  video.destroy()
}

// 13. A seek to the very end can leave YouTube's clock on an earlier second. The end is kept,
//     nothing is counted, and seeking back works. (Seen with the real player.)
{
  net.mode='ok'
  const {video,seen}=make()
  await sleep(40)
  const player=players.at(-1)
  video.currentTime=30
  await video.play()
  await sleep(500)
  video.pause()
  await sleep(30)
  const counted=total(video)
  video.currentTime=591
  await sleep(20)
  player.time=30.5; player.state=ENDED; player.events.onStateChange({data:ENDED})
  assert.equal(video.ended,true)
  assert.equal(video.currentTime,591)
  assert.equal(total(video),counted)
  video.currentTime=40
  assert.equal(video.ended,false)
  await sleep(20)
  assert.equal(Math.round(video.currentTime),40)

  // 14. If YouTube drops playback part-way, the lesson shows as paused, not as playing.
  await video.play()
  await sleep(300)
  assert.equal(video.paused,false)
  seen.length=0
  player.time=player.now(); player.state=UNSTARTED; player.events.onStateChange({data:UNSTARTED})
  assert.equal(video.paused,true)
  assert.deepEqual(seen.filter(n=>n==='pause'),['pause'])
  video.destroy()
}

// 15. A player that answers after its wait ran out can play after all: the timeout is cleared
//     in full, so saving and playback work. A refused video stays failed if a late answer follows.
{
  net.mode='silent'
  const {video,seen}=make({patience:60})
  await sleep(120)
  assert.deepEqual(video.error,{code:'timeout'})
  const player=players.at(-1)
  player.events.onReady({target:player})
  assert.equal(video.error,null)
  assert.equal(video.readyState,4)
  assert.deepEqual(seen,['error','loadedmetadata'])
  video.currentTime=50
  await video.play()
  await sleep(900)
  video.pause()
  await sleep(30)
  assert.equal(video.played.length,1)
  assert.ok(video.played.start(0)>=50 && video.played.end(0)<51.3)
  player.fail(150)
  player.events.onReady({target:player})
  assert.deepEqual(video.error,{code:'youtube-150'})
  assert.equal(video.readyState,0)
  video.destroy()
  net.mode='ok'
}

console.log('lecture player: 15 checks passed')
