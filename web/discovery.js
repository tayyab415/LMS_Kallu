import { $, api, busy, courseArt, dismiss, escape as e, findLesson, icon,
  modal, modalTitle, owner, time } from './shared.js'

// Exact title matches remain available while the optional chapter index loads.
export function openSearch(state, openMoment, initial='', place=null, here=false) {
  let timer, controller
  let scoped=Boolean(here && place)
  function cancel() {
    clearTimeout(timer)
    controller?.abort()
  }
  const dialog=modal(`${modalTitle('Search courses and lessons')}
    <label class="search-input">${icon('search')}<input type="search" autofocus autocomplete="off"
      aria-label="Search for a title, idea or picture" maxlength="180"
      placeholder="Try “why do photos blur?”"></label>
    ${place?`<div class="scope" role="group" aria-label="Where to search">
      <button data-scope="all">All courses</button>
      <button data-scope="here">This lesson up to ${time(place.at)}</button></div>`:''}
    <div class="search-tip">Describe an idea or a picture in English, Hindi or Hinglish.</div>
    <div class="found"><div class="titles"></div><div class="moments"></div></div>
    <div class="search-status" role="status"></div>`,'search-dialog',cancel)
  const input=$('input',dialog), list=$('.found',dialog)
  const titles=$('.titles',list), moments=$('.moments',list), status=$('.search-status',dialog)

  function showMoments(heading, hits) {
    moments.innerHTML=`<h3>${heading}</h3>`+hits.map(({lesson,topic,preview})=>{
      const l=findLesson(state,lesson), c=owner(state,lesson), ch=l.chapters[topic]
      const detail=preview?`<small class="search-line">${preview.source==='visual'
        ?`<b>On screen</b> ${e(preview.text)}`:`“${e(preview.text)}”`}</small>`:''
      return `<button data-moment="${lesson}" data-topic="${topic}">${courseArt(c)}
        <span>${e(ch.title)}<small>${e(l.title)} · ${e(c.title)}</small>${detail}</span>
        <strong>${icon('play',13)}${time(ch.start)}</strong></button>`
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
        <span>${e(title)}<small>${id?e(c.title):c.lessons.length+' lessons · '+time(c.duration)}</small></span>${icon('chevron',16)}</a>`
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
      if(recent.length) showMoments('Recent sections',recent)
      return
    }
    if(raw.length<2) {
      if(!rows.length)status.textContent=scoped?'Search the sections you’ve reached in this lesson.':'Type another letter to search inside lessons.'
      return
    }
    status.textContent='Looking for moments in the videos…'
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
        status.textContent=scoped?'Video search is unavailable. Choose a section in the transcript.':
          'Searching titles only. Video search is unavailable on this device.'
        return
      }
      if(!found.hits.length) {
        status.textContent=scoped?'No close match so far. Try a different description or search all courses.':
          rows.length?'':'No close match. Try a different description or title.'
        return
      }
      showMoments(scoped?'Possible matches so far':'Possible matches in videos',found.hits)
      status.textContent=found.hits.length===1?'1 video moment found.':found.hits.length+' video moments found.'
    },220)
  }
  list.onclick=ev=>{
    if(ev.target.closest('a')){dismiss();return}
    const b=ev.target.closest('[data-moment]')
    if(!b)return
    const {moment,topic}=b.dataset
    const course=owner(state,moment)
    cancel()
    if(course.enrolled){openMoment(moment,topic);return}
    const ch=findLesson(state,moment).chapters[Number(topic)]
    modal(`${modalTitle(ch.title)}
      <p class="dialog-intro">Add ${e(course.title)} to your courses and start at ${time(ch.start)}.
      You can set a time limit or take the quick check from the course map.</p>
      <div class="form-actions"><button class="button primary wide" data-add-moment>${icon('play',17)} Add course and play</button>
        <button class="button plain wide" data-results>Back to results</button></div>`)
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
