// A lecture plays in YouTube's own embed, straight from its creator's upload.
// This file wraps that player in the small part of the <video> interface the
// controls use, so play, pause, seek, speed, the progress map and the pause
// rule work the same way for a lecture as for one of Orbit's films.

const API='https://www.youtube.com/iframe_api'
const HOST='https://www.youtube-nocookie.com'
const WAIT=12000   // If the player has not answered by then, show the section list instead.

export const watchUrl=(video,seconds=0)=>
  `https://www.youtube.com/watch?v=${video}${seconds>0?'&t='+Math.floor(seconds)+'s':''}`

let loading
function loadApi() {
  loading ??= new Promise((resolve,reject)=>{
    if(window.YT?.Player){resolve(window.YT);return}
    const before=window.onYouTubeIframeAPIReady
    window.onYouTubeIframeAPIReady=()=>{before?.();resolve(window.YT)}
    const script=document.createElement('script')
    script.src=API
    script.async=true
    script.onerror=()=>{loading=null;script.remove();reject(new Error('offline'))}
    document.head.append(script)
  })
  return loading
}

export class LectureVideo extends EventTarget {
  #holder; #id; #length; #title
  #player=null; #frame=null; #ready=false; #started=false; #wantPlay=false; #paused=true
  #ended=false; #error=null; #time=0; #rate=1; #volume=1; #muted=false; #captions=false
  #ranges=[]; #open=null; #seen=null; #poll=0; #wait=0; #gone=false; #build=0; #patience; #settled=false
  textTracks=[]

  constructor(holder,{video,length,title,patience=WAIT}) {
    super()
    this.#holder=holder
    this.#id=video
    this.#length=length
    this.#title=title
    this.#patience=patience
    this.load()
  }

  // --- the <video> subset ---------------------------------------------------
  get readyState() { return this.#ready?4:0 }
  get error() { return this.#error }
  get paused() { return this.#paused }
  get ended() { return this.#ended }
  get duration() { return this.#length }
  get currentTime() {
    // At the end YouTube's own clock can show an earlier second, so the end is kept here.
    if(this.#started && this.#ready && !this.#ended) {
      const t=Number(this.#player.getCurrentTime?.())
      if(Number.isFinite(t))this.#time=Math.min(t,this.#length)
    }
    return this.#time
  }
  set currentTime(value) {
    const t=Math.max(0,Math.min(this.#length,Number(value)||0))
    this.#close()          // A seek ends the stretch being played. It earns nothing.
    this.#time=t
    this.#seen=null
    if(t<this.#length-.5)this.#ended=false
    // Seeking a player that has not started would start it, so the place is kept for play().
    if(this.#started && this.#ready)this.#player.seekTo(t,true)
    setTimeout(()=>{if(!this.#gone)this.#emit('seeked')},0)
  }
  get playbackRate() { return this.#rate }
  set playbackRate(value) {
    this.#rate=value
    if(this.#ready)this.#player.setPlaybackRate(value)
  }
  get volume() { return this.#volume }
  set volume(value) {
    this.#volume=value
    if(this.#ready)this.#player.setVolume(Math.round(value*100))
    this.#emit('volumechange')
  }
  get muted() { return this.#muted }
  set muted(value) {
    this.#muted=Boolean(value)
    if(this.#ready)this.#player[this.#muted?'mute':'unMute']()
    this.#emit('volumechange')
  }
  get played() {
    const all=this.#open?[...this.#ranges,this.#open]:this.#ranges
    return {length:all.length,start:i=>all[i][0],end:i=>all[i][1]}
  }
  async play() {
    if(!this.#ready)throw Object.assign(new Error('not ready'),{name:'AbortError'})
    this.#wantPlay=true
    if(this.#ended){this.#ended=false;this.#time=0;this.#started=false}
    if(!this.#started) {
      this.#started=true
      this.#player.seekTo(this.#time,true)
    }
    this.#player.playVideo()
  }
  pause() {
    this.#wantPlay=false
    if(this.#paused)return
    this.#time=this.currentTime   // keep the last position before the player answers
    this.#paused=true
    this.#close()
    if(this.#ready)this.#player.pauseVideo()
    setTimeout(()=>{if(!this.#gone)this.#emit('pause')},0)
  }
  /** Start again after a failure. */
  load() {
    this.#teardown()
    this.#error=null
    this.#ready=this.#started=this.#wantPlay=this.#settled=false
    this.#paused=true
    const build=++this.#build
    const frame=document.createElement('iframe')
    const query=new URLSearchParams({enablejsapi:1,origin:location.origin,controls:0,disablekb:1,fs:0,rel:0,
      playsinline:1,iv_load_policy:3})
    frame.src=`${HOST}/embed/${this.#id}?${query}`
    frame.title=this.#title
    frame.allow='autoplay; encrypted-media; picture-in-picture'
    // The page sends no referrer anywhere else. YouTube needs the site origin to allow an embed.
    frame.referrerPolicy='strict-origin-when-cross-origin'
    // Orbit's own controls drive the player, so keyboard focus stays on the page.
    frame.tabIndex=-1
    this.#holder.replaceChildren(frame)
    this.#frame=frame
    this.#wait=setTimeout(()=>{if(build===this.#build && !this.#ready)this.#fail('timeout')},this.#patience)
    loadApi().then(YT=>{
      if(build!==this.#build || this.#gone)return
      this.#player=new YT.Player(frame,{events:{
        onReady:()=>{if(build===this.#build)this.#onReady()},
        onStateChange:ev=>{if(build===this.#build)this.#onState(ev.data)},
        onPlaybackRateChange:ev=>{if(build===this.#build)this.#rate=ev.data},
        onError:ev=>{if(build===this.#build)this.#fail('youtube-'+ev.data)},
      }})
    },()=>{if(build===this.#build)this.#fail('offline')})
  }
  /** Captions come from the creator's own tracks, when the video has them. */
  setCaptions(on) {
    this.#captions=Boolean(on)
    if(!this.#ready)return
    try {
      if(on)this.#player.loadModule('captions')
      else this.#player.unloadModule('captions')
    } catch { /* The lecture still plays without them. */ }
  }
  destroy() {
    this.#gone=true
    this.#close()
    this.#teardown()
  }

  // --- inside ----------------------------------------------------------------
  #emit(name) { this.dispatchEvent(new Event(name)) }
  #teardown() {
    clearInterval(this.#poll)
    clearTimeout(this.#wait)
    this.#close()
    try { this.#player?.destroy?.() } catch { /* The frame is removed either way. */ }
    this.#player=null
    this.#frame?.remove()
    this.#frame=null
  }
  #fail(code) {
    if(this.#gone)return
    clearInterval(this.#poll)
    clearTimeout(this.#wait)
    this.#close()
    this.#ready=false
    this.#paused=true
    this.#error={code}
    this.#emit('error')
  }
  #onReady() {
    // A player that answers after its wait ran out can play after all, so the timeout is
    // cleared in full. A video YouTube refused stays failed until the learner tries again.
    if(this.#error && this.#error.code!=='timeout')return
    clearTimeout(this.#wait)
    this.#error=null
    this.#ready=true
    this.#player.setVolume(Math.round(this.#volume*100))
    if(this.#muted)this.#player.mute()
    this.#poll=setInterval(()=>this.#tick(),250)
    this.#emit('loadedmetadata')
  }
  #onState(state) {
    const S=window.YT.PlayerState
    if(state===S.PLAYING) {
      if(!this.#wantPlay){this.#player.pauseVideo();return}   // paused while it was still buffering
      this.#ended=false
      if(this.#rate!==1 && this.#player.getPlaybackRate()!==this.#rate)this.#player.setPlaybackRate(this.#rate)
      if(this.#paused){this.#paused=false;this.#seen=null;this.#emit('play')}
      // YouTube may show captions by its own default. The learner's choice here decides.
      if(!this.#settled) {
        this.#settled=true
        this.setCaptions(this.#captions)
        setTimeout(()=>{if(!this.#gone && this.#ready)this.setCaptions(this.#captions)},1500)
      }
    } else if(state===S.PAUSED) {
      this.#tick()
      this.#wantPlay=false
      if(!this.#paused){this.#paused=true;this.#close();this.#emit('pause')}
    } else if(state===S.UNSTARTED && this.#started && !this.#paused) {
      // YouTube dropped playback, for example when the connection went. Show it as paused.
      this.#tick()
      this.#wantPlay=false
      this.#paused=true
      this.#close()
      this.#emit('pause')
    } else if(state===S.ENDED) {
      this.#tick()
      this.#close()
      this.#wantPlay=false
      this.#ended=true
      this.#time=this.#length
      const was=this.#paused
      this.#paused=true
      if(!was)this.#emit('pause')
      this.#emit('ended')
    }
  }
  #close() {
    if(this.#open && this.#open[1]-this.#open[0]>.05)this.#ranges.push(this.#open)
    this.#open=null
    this.#seen=null
  }
  // Watch time is built here, from playback the page has seen happen. A stretch grows
  // only while the player is playing and its clock moves no faster than real time at
  // the chosen speed. Any jump closes the stretch, so a seek can never count.
  #tick() {
    if(!this.#ready || !this.#started)return
    const before=this.#time, t=this.currentTime, now=performance.now()
    const playing=!this.#paused && this.#player.getPlayerState?.()===window.YT.PlayerState.PLAYING
    if(playing && this.#seen) {
      const gain=t-this.#seen.t
      const allowed=(now-this.#seen.at)/1000*this.#rate+.75
      if(gain>=-.05 && gain<=allowed) {
        if(this.#open)this.#open[1]=Math.max(this.#open[1],t)
        else if(gain>0)this.#open=[this.#seen.t,t]
      } else this.#close()
    } else if(!playing)this.#close()
    this.#seen=playing?{t,at:now}:null
    if(Math.abs(t-before)>.01)this.#emit('timeupdate')
  }
}
