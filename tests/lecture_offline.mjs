// The lecture wrapper with the network cut. Run: node tests/lecture_offline.mjs
import assert from 'node:assert/strict'
import {copyFileSync, mkdtempSync, rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const sleep=ms=>new Promise(r=>setTimeout(r,ms))
let online=false, asked=0
globalThis.location={origin:'http://127.0.0.1:8765'}
globalThis.window=globalThis
globalThis.document={
  createElement:tag=>({tag, remove(){this.removed=true}}),
  head:{append(script){
    asked++
    setTimeout(()=>{
      if(!online){script.onerror();return}
      window.YT={PlayerState:{PLAYING:1,PAUSED:2,ENDED:0},Player:class {
        constructor(frame,{events}){setTimeout(()=>events.onReady({}),5)}
        setVolume(){} destroy(){}
      }}
      window.onYouTubeIframeAPIReady()
    },5)
  }},
}
const dir=mkdtempSync(join(tmpdir(),'orbit-lecture-'))
copyFileSync(new URL('../web/youtube.js',import.meta.url),join(dir,'youtube.mjs'))
const {LectureVideo}=await import(pathToFileURL(join(dir,'youtube.mjs')))
rmSync(dir,{recursive:true})

const seen=[]
const video=new LectureVideo({replaceChildren(){}},{video:'fNk_zzaMoSs',length:591,title:'Vectors'})
for(const name of ['loadedmetadata','error'])video.addEventListener(name,()=>seen.push(name))
await sleep(40)
assert.deepEqual(seen,['error'])               // quickly, not after the long wait
assert.deepEqual(video.error,{code:'offline'})
assert.equal(video.readyState,0)
assert.equal(video.played.length,0)
video.load()                                    // Try again while still offline
await sleep(40)
assert.deepEqual(seen,['error','error'])
online=true
video.load()                                    // and once the connection is back
await sleep(60)
assert.deepEqual(seen,['error','error','loadedmetadata'])
assert.equal(video.error,null)
assert.equal(asked,3)
video.destroy()
console.log('lecture offline: recovers after two failed loads')
