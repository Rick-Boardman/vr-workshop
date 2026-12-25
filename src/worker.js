// Call from a dedicated worker. Only the trusted host supplies the guest API and scene adapter.
export function installWorker({createModule,api,motionSource,bounds,sceneAdapter,near,far,visibleAtStart}){
// No native bindings, module loader, DOM, fetch or save handles in the guest.
let vm,deadline
function evaluate(code,output=false){
 deadline=Date.now()+60
 const result=vm.evalCode(code)
 const handle=result.error||result.value
 try{
  if(result.error)throw Error(vm.getString(handle).slice(0,220))
  if(output){
   if(vm.typeof(handle)!=='string')throw Error('Expected a frame')
   const raw=vm.getString(handle)
   if(raw.length>48000)throw Error('Frame exceeds 48KB')
   return JSON.parse(raw)
  }
 }finally{handle.dispose()}
}
function render(t,p){
 const rows=evaluate('parts.length=0;collect('+JSON.stringify(t)+','+JSON.stringify(p)+');JSON.stringify(parts)',true)
 if(!Array.isArray(rows)||!rows.length||rows.length>160)throw Error('No valid parts at t='+t+'. Return a nonempty array of at most 160 parts.')
 if(rows.some(r=>r?.[0]==='actor')&&(rows.length>8||rows.some(r=>r[0]!=='actor'||Math.abs(r[8])>1||Math.abs(r[10])>1)))throw Error('Invalid actor pose')
 let sections=0
 for(const row of rows){
  const shape=row?.[0]
  if(Array.isArray(shape)){
   sections+=shape.length
   if(shape.length<2||shape.length>20||sections>240)throw Error('Mesh needs 2..20 sections, 240 total')
   let prior=-1
   for(const ring of shape){
    if(!Array.isArray(ring)||ring.length<2||ring.length>5||!ring.every(Number.isFinite))throw Error('Invalid mesh section')
    const [y,w,d=w,x=0,z=0]=ring
    if(y<=prior||y<0||y>1||w<=0||d<=0||2*Math.abs(x)+w>1||2*Math.abs(z)+d>1)
     throw Error('Mesh section out of bounds or out of order: '+JSON.stringify(ring))
    prior=y
   }
   if(shape[0][0]!==0||prior!==1)throw Error('Mesh must start at 0 and end at 1')
  }
  if(!Array.isArray(row)||row.length!==11||(!Array.isArray(shape)&&!['actor','ball','cylinder','box','cone'].includes(shape))||
    typeof row[1]!=='string'||!/^#[0-9a-f]{6}$/i.test(row[1])||
    !row.slice(2).every(Number.isFinite)||row.slice(5,8).some(v=>v<=0||v>9)||
    bounds.some(([lo,hi],i)=>row[2+i]<lo||row[2+i]>hi))
   throw Error('Invalid draw call at t='+t+' (shape,color,x,y,z,width,height,depth,rx,ry,rz). Check positive dimensions and stage limits: '+
    JSON.stringify(Array.isArray(shape)?['profile',...row.slice(1)]:row).slice(0,220))
 }
 for(const r of rows){
  if(r[0]!=='actor'&&!r[8]&&!r[10]&&r[3]<r[6]/2){
   const penetration=r[6]/2-r[3]
   if(penetration>.25||r[3]<0)throw Error('Below ground. Set center y to '+r[6]/2+' or higher: '+JSON.stringify(r))
   r[3]=r[6]/2
  }
 }
 return rows
}
self.onmessage=async({data})=>{
 try{
  if(data.source!==undefined){
   if(typeof data.source!=='string'||data.source.length>15000)throw Error('Invalid source')
   const lib=await createModule()
   vm=lib.newContext()
   vm.runtime.setMemoryLimit(8*1024*1024)
   vm.runtime.setMaxStackSize(256*1024)
   vm.runtime.setInterruptHandler(()=>Date.now()>deadline)
   // Instrument only disposable trials. Record observed motion, never trust guest text.
   const trace=data.test?`
    const positions=[],originalMotion=motion,actorIds=new WeakMap()
    let nextId=0
    motion={...originalMotion,stepCreature(a,options){
     const result=originalMotion.stepCreature(a,options)
     if(!actorIds.has(a))actorIds.set(a,nextId++)
     if(positions.length<8)positions.push([actorIds.get(a),a.x,a.z,a.activity])
     return result
    }}
   `:''
   evaluate(motionSource+trace+'\n'+api+'\nconst runFrame=(()=>{\n'+data.source+'\nreturn frame})()\n'+`
    ${sceneAdapter}`)
  }
  if(data.street)evaluate('street='+JSON.stringify(data.street))
  if(data.test){
   if(data.probe){
    const trace=[],poses=[]
    const target=data.probe==='near'?near:far
    for(let i=0;i<=130;i++){
     const rows=render(i/10,{...target,yaw:0,dt:i ? .1 : 0})
     if(data.study){
      if(rows.some(row=>row[0]!=='actor'))throw Error('Invalid motion study')
      poses.push(rows)
     }
     if(i%5)continue
     const actors=evaluate('JSON.stringify(positions)',true)
     if(!Array.isArray(actors)||actors.length>8)throw Error('Invalid motion sample')
     const frame=[]
     for(const a of actors){
      if(!Array.isArray(a)||a.length!==4||!a.slice(0,3).every(Number.isFinite))continue
      const [id,x,z,mode]=a
      const part=rows.find(r=>Math.hypot(r[2]-x,r[4]-z)<.6)
      if(!part)continue
      if(!['rest','wander','follow','pursue','flee','watch','blocked','detour'].includes(mode))continue
      const item=[id,Math.round(x*100)/100,Math.round(z*100)/100,mode]
      if(part[0]==='actor')item.push(Math.round((part[6]-1)*100)/100)
      frame.push(item)
     }
     trace.push(frame)
    }
    postMessage({trace,poses});return
   }
   let peak=0,visible=false,sample,usesMotion=false
   const frames=[]
   for(let i=0;i<=60;i++){
    const t=i/10
    const rows=render(t,{x:Math.sin(t),z:t<1?4:Math.cos(t)*1.5,yaw:0,dt:i ? .1 : 0})
    peak=Math.max(peak,rows.length)
    if(!usesMotion)usesMotion=evaluate('JSON.stringify(positions.length>0)',true)
    if(i===6)sample=rows
    if(i===6||i===30||i===60)frames.push(rows)
    if(i===0)visible=rows.some(visibleAtStart)
   }
   for(const t of [8,13,21,34])render(t,{x:Math.sin(t),z:0,yaw:0,dt:.1})
   if(!visible)throw Error('Nothing visible from the entrance on frame zero')
   postMessage({peak,sample,frames,usesMotion})
  }else postMessage({rows:render(data.t,data.p)})
 }catch(e){postMessage({error:String(e).slice(0,260)})}
}
}
