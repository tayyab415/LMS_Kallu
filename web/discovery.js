import { $, api, busy, courseArt, dismiss, escape as e, findLesson, icon,
  modal, modalTitle, owner, time } from './shared.js'
import { t, tn } from './i18n.js'

// Exact title matches remain available while the optional chapter index loads.
export function openSearch(state, openMoment, initial='', place=null, here=false) {
  let timer, controller
  let scoped=Boolean(here && place)
  function cancel() {
    clearTimeout(timer)
    controller?.abort()
  }
  const dialog=modal(`${modalTitle(t('search.title'))}
    <label class="search-input">${icon('search')}<input type="search" autofocus autocomplete="off"
      aria-label="${t('search.inputLabel')}" maxlength="180"
      placeholder="${t('search.placeholder')}"></label>
    ${place?`<div class="scope seg" role="group" aria-label="${t('search.scopeLabel')}">
      <button data-scope="all">${t('search.scope.all')}</button>
      <button data-scope="here">${t('search.scope.here',{time:time(place.at)})}</button></div>`:''}
    <div class="search-tip">${t('search.tip')}</div>
    <div class="found"><div class="titles"></div><div class="moments"></div></div>
    <div class="search-status" role="status"></div>`,'search-dialog',cancel)
  const input=$('input',dialog), list=$('.found',dialog)
  const titles=$('.titles',list), moments=$('.moments',list), status=$('.search-status',dialog)

  function showMoments(heading, hits) {
    moments.innerHTML=`<h3>${heading}</h3>`+hits.map(({lesson,topic,preview,start,text,lang})=>{
      const l=findLesson(state,lesson), c=owner(state,lesson), ch=l.chapters[topic]
      // A lecture hit is a passage of what was said, with the second it starts at.
      // A preview that is not a line of the narration is labelled as a summary, without quote marks.
      const detail=text?`<small class="search-line" ${lang?`lang="${lang}"`:''}>“${e(text)}”</small>`:preview?`<small class="search-line">${preview.source==='visual'
        ?`<b>${t('search.onScreen')}</b> `:preview.summary?`<b>${t('search.summary')}</b> `:''}<span ${preview.lang?`lang="${preview.lang}"`:''}>${
        preview.source==='visual'||preview.summary?e(preview.text):`“${e(preview.text)}”`}</span></small>`:''
      return `<button data-moment="${lesson}" data-topic="${topic}" ${start==null?'':`data-start="${start}"`}>${courseArt(c)}
        <span>${e(ch.title)}<small>${e(l.title)} · ${e(c.title)}</small>${detail}</span>
        <strong>${icon('play',12)}${time(start ?? ch.start)}</strong></button>`
    }).join('')
  }

  function update() {
    cancel()
    const raw=input.value.trim()
    const query=raw.toLocaleLowerCase()
    for(const b of dialog.querySelectorAll('[data-scope]')){
      b.setAttribute('aria-pressed',String(scoped===(b.dataset.scope==='here')))
    }
    const rows=[]
    for(const c of scoped?[]:state.courses) {
      const row=(title,id='')=>`<a href="${id && c.enrolled?'#watch/'+id:'#course/'+c.id}">${courseArt(c)}
        <span>${e(title)}<small>${id?e(c.title):tn('common.lessons',c.lessons.length)+' · '+time(c.duration)}</small></span>${icon('chevron',16)}</a>`
      if(c.title.toLocaleLowerCase().includes(query))rows.push(row(c.title))
      if(query)for(const l of c.lessons)if(l.title.toLocaleLowerCase().includes(query))rows.push(row(l.title,l.id))
    }
    list.scrollTop=0
    titles.innerHTML=rows.join('')
    moments.replaceChildren()
    status.textContent=''
    if(!raw && scoped) {
      const recent=findLesson(state,place.lesson).chapters
        .map(({end},topic)=>({lesson:place.lesson,topic,end}))
        .filter(ch=>ch.end<=place.at).slice(-3).reverse()
      if(recent.length) showMoments(t('search.recent'),recent)
      return
    }
    if(raw.length<2) {
      if(!rows.length)status.textContent=t(scoped?'search.status.reached':'search.status.more')
      return
    }
    status.textContent=t('search.status.looking')
    controller=new AbortController()
    const {signal}=controller
    timer=setTimeout(async()=>{
      let found
      try {
        const params={q:raw,preview:true}
        if(scoped){
          await place.saved
          if(signal.aborted)return
          params.lesson=place.lesson
          params.at=place.at
        }
        found=await api('find',params,{signal})
      } catch(err){
        if(!signal.aborted && dialog.open && input.isConnected)status.textContent=err.message
        return
      }
      if(signal.aborted || !input.isConnected || !dialog.open)return
      if(!found?.available) {
        status.textContent=t(scoped?'search.status.offHere':'search.status.off')
        return
      }
      if(!found.hits.length) {
        status.textContent=scoped?t('search.status.noneHere'):rows.length?'':t('search.status.none')
        return
      }
      showMoments(t(scoped?'search.matchesHere':'search.matches'),found.hits)
      status.textContent=tn('search.found',found.hits.length)
    },220)
  }
  list.onclick=ev=>{
    if(ev.target.closest('a')){dismiss();return}
    const b=ev.target.closest('[data-moment]')
    if(!b)return
    const {moment,topic,start}=b.dataset
    const course=owner(state,moment)
    cancel()
    if(course.enrolled){openMoment(moment,topic,undefined,start);return}
    const ch=findLesson(state,moment).chapters[Number(topic)]
    modal(`${modalTitle(ch.title)}
      <p class="dialog-intro">${t('search.add.text',{title:e(course.title),time:time(ch.start)})}
      ${t('search.add.more')}</p>
      <div class="form-actions"><button class="button primary wide" data-add-moment>${icon('play',16)} ${t('search.add.go')}</button>
        <button class="button plain wide" data-results>${t('search.add.back')}</button></div>`)
    const go=$('[data-add-moment]',dialog)
    go.onclick=()=>busy(go,async()=>{
      const result=await api('path',{course:course.id,budget:null})
      if(dialog.open && go.isConnected)openMoment(moment,topic,result.state)
    })
    $('[data-results]',dialog).onclick=()=>openSearch(state,openMoment,input.value,place,scoped)
  }
  for(const b of dialog.querySelectorAll('[data-scope]')){
    b.onclick=()=>{
      scoped=b.dataset.scope==='here'
      update()
      input.focus()
    }
  }
  input.oninput=update
  input.onkeydown=ev=>{
    if(ev.isComposing)return
    if(ev.key==='Enter')$('a,button',list)?.click()
    if(ev.key==='Escape'){ev.preventDefault();dismiss()}
  }
  input.value=initial
  update()
}
