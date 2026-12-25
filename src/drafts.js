// Generated source is data, never a browser script. Drafts live outside the party save.
export function archive(slot,action){
 return new Promise((resolve,reject)=>{
  const request=indexedDB.open(slot+'.workshop',1)
  request.onupgradeneeded=()=>request.result.createObjectStore('drafts',{keyPath:'id'})
  request.onerror=()=>reject(request.error)
  request.onsuccess=()=>{
   const db=request.result
   try{
    const tx=db.transaction('drafts','readwrite')
    const result=action(tx.objectStore('drafts'))
    tx.oncomplete=()=>resolve(result.result)
    tx.onabort=()=>reject(tx.error)
   }catch(e){reject(e)}
   finally{db.close()}
  }
 })
}

// Never trade away a criterion that already passed. A failed build is useful
// for diagnostics, but cannot replace a runnable candidate.
export function record(book,entry){
 const old=book.entries[book.best]
 book.entries.push(entry)
 const improves=!old||(!old.runnable&&entry.runnable)||
  (entry.runnable&&old.runnable&&!old.passed&&
   (entry.passed||(entry.failed.every(k=>old.failed.includes(k))&&
    (entry.failed.length<old.failed.length||entry.score>old.score))))
 if(improves)book.best=book.entries.length-1
 book.stalled=!improves||!entry.runnable
 return improves
}

export function repairFrom(book){
 const best=book.entries[book.best],last=book.entries.at(-1)
 if(!best)return null
 const ref=best.runnable?best:last
 return {source:ref.draft.operations[0]?.[2]||'',picture:ref.picture,
  diagnostic:ref.note+(ref.trace?' Measured player ranges · '+ref.trace:'')+
   (last===ref?'':' Avoid the latest regression. '+last.note),
  strategy:book.stalled?'rework':'refine'}
}

// Rebuild the active set from the ordered history for preview, keep and undo.
export function applyCreation(sources,designs,edition,operation,value){
 if(sources.length!==designs.length)throw Error('Inconsistent creation history')
 const remove=operation==='removeExtension'
 if(!remove&&operation!=='extension')throw Error('Unknown creation operation')
 const slot=remove?value:edition.replaces??sources.length
 if(!Number.isInteger(slot)||slot<0||slot>=sources.length&&
   (remove||edition.replaces!=null))throw Error('Invalid creation slot')
 if(remove){sources.splice(slot,1);designs.splice(slot,1)}
 else {sources[slot]=value;designs[slot]=edition}
}
