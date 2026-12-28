import { $, $$, escape as e, icon, modal, modalTitle, span, time, toast } from './shared.js'
import { lang, t } from './i18n.js'
import { watchUrl } from './youtube.js'

const rates=[.25,.5,.75,1,1.25,1.5,1.75,2]
const button=(action,glyph,label,key='',size=21)=>
  `<button type="button" class="control ctrl-${action}" data-action="${action}" aria-label="${label}" title="${label}${key?' ('+key+')':''}">${icon(glyph,size)}</button>`

// The picture, then a flat control bar under it. Captions come in one language: the page's.
export function stageHTML(lesson, poster) {
  // A YouTube lecture plays in its creator's embed, with the creator's own captions.
  const external=lesson.source, length=span(lesson)
  // A library lecture brings its own files; a course lesson has one caption file per language.
  const captions=lesson.captions ? lesson.captions[lang()] || lesson.captions.en :
    `/media/${lesson.id}${lang()==='en'?'':'.'+lang()}.vtt`
  // A library lecture's captions stay in the recording's language when the page's is missing.
  const spoken=lesson.captions && !lesson.captions[lang()] ? 'en' : lang()
  return `<div class="stage paused ${external?'lecture':''} ${length>=3600?'long':''}" id="stage" role="region" tabindex="0" aria-label="${t('controls.player',{title:e(lesson.title)})}">
    <div class="picture">
      ${external?'<div id="film" class="lecture-frame"></div>':
      `<video id="film" aria-label="${e(lesson.title)}" preload="${lesson.media?'metadata':'auto'}" playsinline poster="${e(poster)}" src="${e(lesson.media || '/media/'+lesson.id+'.mp4')}">
        ${captions?`<track label="${spoken===lang()?t('controls.captionLanguage'):'English'}" kind="captions" srclang="${spoken}" src="${e(captions)}">`:''}
      </video>`}
      <div class="hud">
        <div class="peek"><button class="peek-button" aria-expanded="false" aria-controls="peek-details"></button>
          <div id="peek-details" hidden></div></div>
        <button class="centre-play" aria-label="${t('controls.playLesson')}" data-action="toggle">${icon('play',28)}</button>
        <div class="flash" aria-hidden="true"></div>
        <div class="subtitles" hidden></div>
      </div>
    </div>
      <div class="controls">
        <div class="scrub"><div class="rail"><div class="played"></div>
          ${external?lesson.chapters.map(ch=>`<i class="part" style="left:${ch.start/length*100}%;width:${(ch.end-ch.start)/length*100}%"></i>`).join(''):
            lesson.chapters.slice(1).map(ch=>`<i style="left:${ch.start/length*100}%"></i>`).join('')}</div>
          <input class="seek" type="range" min="0" max="${length}" step=".01" value="0" aria-label="${t('controls.seek')}">
          <output class="preview-time" hidden></output>
        </div>
        <div class="control-row">
          ${button('toggle','play',t('controls.play'),'K',24)}${button('next','next',t('controls.next'),'Shift+N',20)}
          <div class="volume">${button('mute','volume',t('controls.mute'),'M',22)}
            <input aria-label="${t('controls.volume')}" class="level" type="range" min="0" max="1" step=".05" value="1"></div>
          <span class="timestamp"><b>0:00</b> <i>/</i> ${time(length)}</span>
          <div class="control-end">
            ${button('cc','cc',t('controls.captions'),'C',23)}
            <div class="rate-wrap"><button class="rate control" lang="en" data-action="speed" aria-label="${t('controls.speed')}" aria-expanded="false" title="${t('controls.speed')}">1×</button>
            <div class="rates" hidden>${rates.map(r=>`<button data-rate="${r}">${r===1?t('controls.normal'):r+'×'}</button>`).join('')}</div></div>
            ${button('theatre','theater',t('controls.theatre'),'T',23)}
            ${button('full','expand',t('controls.full'),'F',21)}
          </div>
        </div>
      </div>
    <div class="film-error" role="alert" hidden>${external?`<span>${t('youtube.cantPlay')}</span>
      <small>${t('youtube.cantPlayHelp')}</small>
      <div class="error-tools"><button class="button light" data-action="reload">${t('common.tryAgain')}</button>
      <a class="button light" target="_blank" rel="noopener" href="${watchUrl(external.video)}">${t('youtube.watch')} ${icon('arrowUp',14)}</a></div>`:
      `<span>${t('controls.loadError')}</span><button class="button light" data-action="reload">${t('common.tryAgain')}</button>`}</div>
  </div>`
}

export function shortcuts() {
  const keys=[
    ['keys.playPause','Space / K'],['keys.skip10','J / L'],['keys.step5','← / →'],
    ['controls.volume','↑ / ↓'],['keys.mute','M'],['controls.captions','C'],['keys.tenth','0 – 9'],
    ['keys.startEnd','Home / End'],['keys.speed','< / >'],['keys.frame',', / .'],
    ['keys.lesson','Shift P / N'],['controls.theatre','T'],['controls.full','F'],['keys.title','?'],
  ]
  modal(`${modalTitle(t('keys.title'))}<dl class="key-guide">${keys.map(([label,key])=>
    `<div><dt>${e(t(label))}</dt><dd><kbd lang="en">${e(key)}</kbd></dd></div>`).join('')}</dl>`)
}

function getSetting(key,fallback) {
  try {return localStorage.getItem('orbit.'+key) ?? fallback} catch {return fallback}
}
function storeSetting(key,value) {
  try {localStorage.setItem('orbit.'+key,value)} catch { /* A private window can still play. */ }
}

export function bindControls(ctx) {
  const {root,video,lesson,event,save,signal,changeTime,onPause,onPlay,next,locked=()=>false} = ctx
  const stage=$('#stage',root)
  const seek=$('.seek',stage)
  const level=$('.level',stage)
  const captions=$('.subtitles',stage)
  const flash=$('.flash',stage)
  const ce=$('.ctrl-cc',stage)
  const label=$('.timestamp b',stage)
  const speedMenu=$('.rates',stage)
  const speedButton=$('.rate',stage)
  const end=span(lesson)
  const track=video.textTracks[0]
  // Captions start on in Hindi, where the narration is English, until the learner turns them off.
  let captioned=getSetting('captions',String(lang()==='hi'))==='true'
  let dragStart=null, loaded=false, failed=false, moving=false, pointerType='mouse', peekOpen=false
  let initialPosition=ctx.startAt
  let feedbackTimer,hideTimer,singleTap,peekTimer,savedVolume=.7
  const on=(node,name,fn,opts={})=>node.addEventListener(name,fn,{...opts,signal})
  const bounded=s=>Math.max(0,Math.min(end,s))
  const elapsed=()=>bounded(video.currentTime)
  // A YouTube lecture lists only some of its sections, so a moment can fall between them.
  const chapter=sec=>lesson.chapters.find(ch=>sec>=ch.start && sec<ch.end) || (lesson.source?null:lesson.chapters.at(-1))
  function wake() {
    stage.classList.remove('idle')
    clearTimeout(hideTimer)
    hideTimer=setTimeout(()=>{
      if(!video.paused&&!moving&&speedMenu.hidden&&!peekOpen&&!stage.querySelector(':focus-visible:not(.stage)'))stage.classList.add('idle')
    },2350)
  }
  function hint(message) {
    flash.textContent=message
    flash.classList.add('show')
    clearTimeout(feedbackTimer)
    feedbackTimer=setTimeout(()=>flash.classList.remove('show'),640)
  }
  function refreshCaptions() {
    const active=captioned && track?.activeCues?.[0]
    captions.hidden=!active
    captions.textContent=active?.text || ''
    video.setCaptions?.(captioned)   // a YouTube lecture shows its creator's own captions
    ce.setAttribute('aria-pressed',String(captioned))
    ce.title=t(captioned?'controls.hideCaptions':'controls.showCaptions')+' (C)'
  }
  function draw() {
    const at=elapsed()
    if (!moving) seek.value=at
    $('.played',stage).style.width=`${Number(seek.value)/end*100}%`
    label.textContent=time(Number(seek.value))
    seek.setAttribute('aria-valuetext',t('controls.timeOf',{at:time(at),end:time(end)}))
    changeTime(at)
  }
  function jump(sec,description) {
    const origin=elapsed(), to=bounded(sec)
    if (!loaded) return
    if(to<origin-.15)event('replay',to)
    else if(to>origin+.15)event('seek',to)
    video.currentTime=to
    if(description)hint(description)
    wake()
    draw()
  }
  function skip(delta) {jump(elapsed()+delta,t('controls.skip',{sign:delta>0?'+':'−',n:Math.abs(delta)}))}
  function rate(speed, tell=true) {
    const r=rates.includes(speed)?speed:1
    video.playbackRate=r
    storeSetting('speed',r)
    speedButton.textContent=r+'×'
    $$('[data-rate]',stage).forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.rate)===r)))
    if(tell){event('speed',r); hint(r+'×')}
    menu(false)
  }
  function menu(open) {
    speedMenu.hidden=!open
    speedButton.setAttribute('aria-expanded',String(open))
    wake()
  }
  function updateVolume() {
    const value=video.muted?0:video.volume
    $('.ctrl-mute',stage).innerHTML=icon(value?'volume':'mute',22)
    const action=t(value?'controls.mute':'controls.unmute')
    $('.ctrl-mute',stage).setAttribute('aria-label',action)
    $('.ctrl-mute',stage).title=action+' (M)'
    level.value=value
    level.style.setProperty('--value',value*100+'%')
  }
  function volume(n) {
    const value=Math.min(1,Math.max(0,Math.round(n*100)/100))
    video.muted=false
    video.volume=value
    if(value>0)savedVolume=value
    storeSetting('volume',value)
    updateVolume()
    hint(Math.round(value*100)+'%')
  }
  async function toggle() {
    if (!video.paused) {video.pause();return}
    if (locked()) return
    if (video.ended || elapsed()>=end)jump(0)
    try { await video.play() } catch (err) {
      if (err.name!=='AbortError' && err.name!=='NotAllowedError')toast(t('controls.pressPlay'))
    }
  }
  const isFull=()=>Boolean(document.fullscreenElement || stage.classList.contains('expanded'))
  function fullState() {
    const full=isFull()
    const b=$('.ctrl-full',stage)
    b.innerHTML=icon(full?'collapse':'expand',21)
    b.title=t(full?'controls.exitFull':'controls.full')+' (F)'
    b.setAttribute('aria-label',t(full?'controls.exitFull':'controls.full'))
    document.body.classList.toggle('expanded-player',full)
    wake()
  }
  async function fullscreen() {
    try{
      if(document.fullscreenElement) await document.exitFullscreen()
      else if(stage.classList.contains('expanded')) stage.classList.remove('expanded')
      else if(stage.requestFullscreen) await stage.requestFullscreen()
      else stage.classList.add('expanded')
    }catch{ stage.classList.toggle('expanded') }
    fullState()
  }
  function playState() {
    const paused=video.paused
    stage.classList.toggle('paused',paused)
    const op='controls.'+(video.ended?'replay':paused?'play':'pause')
    const center=$('.centre-play',stage)
    center.innerHTML=icon(video.ended?'replay':'play',28)
    center.setAttribute('aria-label',t(op+'Lesson'))
    const b=$('.ctrl-toggle',stage)
    b.innerHTML=icon(video.ended?'replay':paused?'play':'pause',24)
    b.setAttribute('aria-label',t(op))
    b.title=t(op)+' (K)'
    wake()
  }
  function showPeek(open) {
    clearTimeout(peekTimer)
    peekOpen=open
    $('.peek-button',stage).setAttribute('aria-expanded',String(open))
    $('#peek-details',stage).hidden=!open
    wake()
  }
  function act(action) {
    switch(action) {
      case 'toggle': toggle();break
      case 'next': next(1);break
      case 'mute':
        if (!video.volume)volume(savedVolume)
        else {video.muted=!video.muted;updateVolume();hint(t(video.muted?'controls.muted':'controls.soundOn'))}
        break
      case 'cc':captioned=!captioned;storeSetting('captions',captioned);refreshCaptions();hint(t(captioned?'controls.captionsOn':'controls.captionsOff'));break
      case 'speed':menu(speedMenu.hidden);break
      case 'theatre':
        root.classList.toggle('theatre')
        $('.ctrl-theatre',stage).setAttribute('aria-pressed',String(root.classList.contains('theatre')))
        break
      case 'full':fullscreen();break
      case 'reload':
        $('.film-error',stage).hidden=true
        failed=false
        if(loaded)initialPosition=elapsed() || lesson.position
        loaded=false
        video.load()
        break
    }
    wake()
  }
  const peek=$('.peek',stage)
  on(peek,'pointerenter',ev=>{if(ev.pointerType==='mouse')showPeek(true)})
  on(peek,'pointerleave',()=>{peekTimer=setTimeout(()=>showPeek(false),180)})
  on(peek,'focusin',()=>{if(pointerType==='keyboard')showPeek(true)})
  on(peek,'focusout',ev=>{if(!peek.contains(ev.relatedTarget))showPeek(false)})
  on($('.peek-button',stage),'click',()=>showPeek(pointerType==='mouse'?true:!peekOpen))
  on(document,'pointerdown',ev=>{
    pointerType=ev.pointerType
    if (!ev.target.closest('.rate-wrap') && !speedMenu.hidden)menu(false)
    if(!peek.contains(ev.target))showPeek(false)
  })
  on(stage,'click',ev=>{
    const action=ev.target.closest('[data-action]')?.dataset.action
    const choice=ev.target.closest('[data-rate]')?.dataset.rate
    if (action) {act(action);return}
    if (choice) {rate(Number(choice));speedButton.focus();return}
    if(ev.target.closest('a,button,input,.controls,.peek,.film-error'))return
    if(pointerType==='touch'){
      const {left,width}=stage.getBoundingClientRect()
      const frac=(ev.clientX-left)/width
      if(singleTap){
        clearTimeout(singleTap);singleTap=null
        if(frac<.4)skip(-10);else if(frac>.6)skip(10);else toggle()
      }else{
        const hidden=stage.classList.contains('idle')
        singleTap=setTimeout(()=>{singleTap=null;if(hidden)wake();else toggle()},245)
      }
    }else if(ev.detail===2){
      clearTimeout(singleTap);singleTap=null;fullscreen()
    }else{
      singleTap=setTimeout(()=>{singleTap=null;toggle()},190)
    }
  })
  on(stage,'pointermove',ev=>{if(ev.pointerType!=='touch')wake()})
  on(stage,'focusin',wake)
  on(stage,'keydown',ev=>{if(ev.key==='Tab')wake()})
  on(document,'fullscreenchange',fullState)
  on(document,'keydown',ev=>{
    if (ev.key==='Tab') {pointerType='keyboard';return}
    if (ev.altKey||ev.ctrlKey||ev.metaKey||ev.defaultPrevented||$('#dialog').open||locked()) return
    if(ev.target.closest('textarea,select,[contenteditable=true],input:not([type=range])'))return
    // The explanation has its own clip and steps. Keys pressed there are not for the lesson behind it.
    if(ev.target.closest('.explanation-dialog,video:not(#film)'))return
    if (ev.key===' ' && ev.target.closest('a,button'))return
    const key=ev.key.toLowerCase()
    if (ev.target===level && key.startsWith('arrow'))return
    const keys={
      k:()=>act('toggle'),' ':()=>act('toggle'),j:()=>skip(-10),l:()=>skip(10),
      arrowright:()=>skip(5),arrowleft:()=>skip(-5),
      arrowup:()=>volume((video.muted?0:video.volume)+.05),
      arrowdown:()=>volume((video.muted?0:video.volume)-.05),
      m:()=>act('mute'),c:()=>act('cc'),f:()=>act('full'),t:()=>act('theatre'),
      '<':()=>rate(rates[Math.max(0,rates.indexOf(video.playbackRate)-1)]),
      '>':()=>rate(rates[Math.min(rates.length-1,rates.indexOf(video.playbackRate)+1)]),
      '.':()=>{if(video.paused)jump(elapsed()+1/24)},',':()=>{if(video.paused)jump(elapsed()-1/24)},
      home:()=>jump(0),end:()=>jump(end),
      '?':()=>{if(!isFull()){video.pause();shortcuts()}},
      escape:()=>{menu(false);showPeek(false);if(stage.classList.contains('expanded'))fullscreen()},
    }
    if(ev.shiftKey && (key==='n'||key==='p'))keys[key]=()=>next(key==='n'?1:-1)
    if(/^[0-9]$/.test(key))keys[key]=()=>jump(end*Number(key)/10)
    if(!Object.hasOwn(keys,key))return
    ev.preventDefault()
    if(ev.repeat&&[' ','k','f','t','m','c'].includes(key))return
    keys[key]()
    wake()
  })
  on(level,'input',()=>volume(Number(level.value)))
  on(video,'volumechange',updateVolume)
  const output=$('.preview-time',stage)
  on(seek,'pointermove',ev=>{
    const box=seek.getBoundingClientRect()
    const when=bounded((ev.clientX-box.left)/box.width*end)
    output.textContent=time(when)+' · '+(chapter(when)?.title ?? t('youtube.notInCourse'))
    output.hidden=false
    output.style.left=`clamp(${output.offsetWidth/2}px,${when/end*100}%,100% - ${output.offsetWidth/2}px)`
    wake()
  })
  on(seek,'pointerleave',()=>{output.hidden=true})
  on(seek,'pointerdown',()=>{moving=true;dragStart=elapsed()})
  on(seek,'input',()=>{
    dragStart??=elapsed()
    video.currentTime=Number(seek.value)
    draw()
  })
  on(seek,'change',()=>{
    moving=false
    const target=Number(seek.value)
    if(dragStart!==null && Math.abs(target-dragStart)>.15)event(target<dragStart?'replay':'seek',target)
    dragStart=null
    draw();save()
  })
  on(seek,'pointercancel',()=>{moving=false;dragStart=null;draw()})
  on(seek,'pointerup',()=>{moving=false;draw()})
  function ready() {
    if (loaded) return
    loaded=true
    // A lesson left at its end starts again: a film from 0:00, a lecture from its first section.
    const start=initialPosition??(lesson.position>=end-.2?(lesson.source?lesson.chapters[0].start:0):Math.max(0,lesson.position))
    if(start>0)video.currentTime=start
    rate(Number(getSetting('speed','1')),false)
    draw();playState()
    // A player that answered only after its error was shown waits for the learner to press play.
    if(ctx.autoplay && !failed)toggle()
    $('.film-error',stage).hidden=true
  }
  if(track){track.mode='hidden';on(track,'cuechange',refreshCaptions)}
  refreshCaptions()
  on(video,'loadedmetadata',ready)
  on(video,'play',()=>{playState();onPlay()})
  on(video,'pause',()=>{
    if(signal.aborted)return
    playState();draw()
    if(!video.ended)event('pause',elapsed())
    save();onPause()
  })
  on(video,'ended',()=>{playState();draw();onPause()})
  on(video,'timeupdate',draw)
  on(video,'seeked',()=>{draw();if(video.paused&&!moving)save()})
  const broken=()=>{failed=true;$('.film-error',stage).hidden=false}
  on(video,'error',broken)
  if(video.error)broken()
  const vol=Number(getSetting('volume','1'))
  if(vol>=0 && vol<=1)video.volume=vol
  if(vol>0)savedVolume=vol
  updateVolume()
  if(video.readyState>=1)ready()
  signal.addEventListener('abort',()=>{
    for(const id of [feedbackTimer,hideTimer,singleTap,peekTimer])clearTimeout(id)
    document.body.classList.remove('expanded-player')
    if(document.fullscreenElement===stage)document.exitFullscreen().catch(()=>{})
  })
  return {jump,toggle,fullscreen}
}
