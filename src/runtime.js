// The host provides a trusted worker running an isolated guest interpreter.
export function runtime({workerURL,surroundings,originZ=0}){
// Only trusted worker code executes in the browser. Guest source goes to QuickJS.
function trial(source,sequence=false,probe=null,study=false){
 return new Promise((resolve,reject)=>{
  const w=new Worker(workerURL)
  const end=(error,sample)=>{clearTimeout(timer);w.terminate();error?reject(Error(error)):resolve(sample)}
  const timer=setTimeout(()=>end('Build exceeded time budget'),8000)
  w.onerror=e=>end(e.message||'Build worker unavailable')
  w.onmessage=e=>end(e.data.error,study?e.data:probe?e.data.trace:sequence?e.data:e.data.sample)
  w.postMessage({source,test:true,probe,study,street:surroundings()})
 })
}
function run(source,paint,fail){
 const worker=new Worker(workerURL)
 let busy=false,started=false,dead=false,timer,elapsed=0,last=0,sent
 function stop(reason){
  if(dead)return
  dead=true;worker.terminate();clearTimeout(timer);fail(reason)
 }
 worker.onerror=e=>stop(e.message||'Build worker unavailable')
 worker.onmessage=({data})=>{
  if(dead)return
  clearTimeout(timer);busy=false
  if(data.error)return stop(data.error)
  try{paint(data.rows)}catch(e){stop(e.message)}
 }
 const tick=(dt,p)=>{
  if(dead)return
  elapsed+=dt
  if(busy)return
  busy=true
  timer=setTimeout(()=>stop('Extension time limit'),started?1800:8000)
  const {x,z,yaw}=p
  const current=surroundings()
  worker.postMessage({source:started?undefined:source,t:elapsed,p:{x,z:z-originZ,yaw,dt:Math.min(.1,elapsed-last)},
   street:current===sent?undefined:current})
  sent=current;last=elapsed
  started=true
 }
 tick.dispose=()=>{dead=true;clearTimeout(timer);worker.terminate()}
 return tick
}
return {trial,run}
}
