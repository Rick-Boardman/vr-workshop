import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {geometryPool} from '@rb/halo/profiles'

export function previewStudio({actors,rigged,prepare,trial,near}){
function detailMap(surface){
  let map
  if(surface&&!rigged(surface)){
   const bytes=atob(surface)
   if(bytes.length!==4096)throw Error('Invalid material')
   const tile=document.createElement('canvas');tile.width=tile.height=64
   const ctx=tile.getContext('2d'),image=ctx.createImageData(64,64)
   for(let i=0;i<4096;i++){
    const n=bytes.charCodeAt(i)
    image.data.set([n,n,n,255],i*4)
   }
   ctx.putImageData(image,0,0)
   map=new T.CanvasTexture(tile)
   map.wrapS=map.wrapT=T.RepeatWrapping;map.repeat.set(2,2)
  }
  return map
}
function studio(rows,surface,ground){
 const map=detailMap(surface)
 const canvas=document.createElement('canvas')
 const renderer=new T.WebGLRenderer({canvas,antialias:true})
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(32,1.25,.05,80)
 const meshTypes={box:new T.BoxGeometry(),ball:new T.SphereGeometry(.5,12,9),
  cylinder:new T.CylinderGeometry(.5,.5,1,14),cone:new T.ConeGeometry(.5,1,9)}
 const materials=[],geometry=geometryPool(meshTypes)
 const rig=rigged(surface)?actors(surface,scene,0):null
 try{
  renderer.setSize(550,440)
  if(rig)rows=rig.paint(rows)
  scene.background=new T.Color(0xb4c6cf)
  const light=new T.DirectionalLight(0xffefdb,2.3)
  light.position.set(4,7,5)
  scene.add(light,new T.HemisphereLight(0xffffff,0x867162,1.6))
  const parts=rig?[]:rows.slice()
  if(ground)parts.push(['box','#908473',0,-.05,0,10,.1,7,0,0,0])
  for(const [kind,color,x,y,z,w,h,d,rx,ry,rz] of parts){
   const mat=new T.MeshStandardMaterial({color,roughness:.8,...(map&&materials.length<rows.length?{map,bumpMap:map,bumpScale:.016}:{})});materials.push(mat)
   const part=new T.Mesh(geometry.resolve(kind),mat)
   part.position.set(x,y,z);part.scale.set(w,h,d);part.rotation.set(rx,ry,rz)
   scene.add(part)
  }
  return {rows,scene,renderer,camera,dispose,rig}
 }catch(error){dispose();throw error}
 function dispose(){
  rig?.dispose();geometry.dispose();map?.dispose()
  materials.forEach(m=>m.dispose())
  Object.values(meshTypes).forEach(g=>g.dispose())
  renderer.dispose()
 }
}
function thumbnail(sample,surface){
 const {rows,scene,renderer,camera,dispose}=studio(sample,surface,true)
 const canvas=renderer.domElement
 try{
  const heading=rigged(surface)?rows[0][9]:0
  const angles=rigged(surface)?[heading,heading+Math.PI/2,heading+Math.PI,heading-.7]:[0,1.2]
  const sheet=document.createElement('canvas')
  sheet.width=1100;sheet.height=angles.length*220
  const ctx=sheet.getContext('2d')
  for(const [i,yaw] of angles.entries()){
   const c=Math.cos(yaw),s=Math.sin(yaw)
   let left=Infinity,right=-Infinity,top=-Infinity,bottom=Infinity,front=-Infinity
   for(const [,,x,y,z,w,h,d,rx,ry,rz] of rows){
    const radius=Math.hypot(w,h,d)/2
    const half=rx||ry||rz?radius:(Math.abs(c)*w+Math.abs(s)*d)/2
    const rise=rx||rz?radius:h/2
    left=Math.min(left,c*x-s*z-half);right=Math.max(right,c*x-s*z+half)
    bottom=Math.min(bottom,y-rise);top=Math.max(top,y+rise)
    front=Math.max(front,s*x+c*z+radius)
   }
   const u=(left+right)/2,v=front+Math.max(.5,(right-left)/1.25,top-bottom)*2
   camera.position.set(c*u+s*v,(bottom+top)/2,s*-u+c*v)
   camera.rotation.y=yaw
   renderer.render(scene,camera)
   ctx.drawImage(canvas,550*(i%2),440*Math.floor(i/2))
  }
  ctx.fillStyle='#182634';ctx.fillRect(548,0,4,sheet.height)
  return sheet.toDataURL('image/jpeg',.88)
 }finally{dispose()}
}

let release
function closeStudy(){
 release?.()
 release=null
}
async function inspectModel(host,el,draft,before){
 closeStudy()
 let cancelled=false,model,controls,observer,animation
 const box=el('section'),hint=el('small','Loading model…'),tools=el('div')
 box.style.cssText='margin:10px auto;text-align:center'
 tools.style.cssText='display:flex;gap:5px;flex-wrap:wrap;justify-content:center;margin:6px 0'
 box.append(hint,tools);host.append(box)
 release=()=>{
  cancelled=true
  cancelAnimationFrame(animation)
  observer?.disconnect()
  controls?.dispose()
  model?.dispose()
  box.remove()
 }
 const source=draft.operations.find(row=>row[1]==='extension')[2]
 try{
  const moving=rigged(draft.surface)
  const [sample]=await Promise.all([trial(source,false,moving?'near':null,moving),prepare(draft.surface)])
  const rows=moving?sample.poses[0]:sample
  if(cancelled)return
  model=studio(moving?[rows[0]]:rows,draft.surface,false)
  const {scene,renderer,camera}=model,canvas=renderer.domElement
  scene.background=new T.Color(0x304550)
  const bounds=new T.Box3().setFromObject(scene,true)
  const center=bounds.getCenter(new T.Vector3()),radius=bounds.getSize(new T.Vector3()).length()/2
  const fit=radius/Math.sin(camera.fov*Math.PI/360)*1.06
  camera.near=radius*.005;camera.far=fit*12
  let heading=moving?rows[0][9]:0
  const eye=(angle,tilt,distance)=>camera.position.setFromSphericalCoords(distance,tilt,angle).add(center)
  eye(heading+.72,1.43,fit)
  canvas.style.cssText='width:100%;height:clamp(220px,36dvh,480px);border-radius:6px;cursor:grab;touch-action:none'
  canvas.setAttribute('aria-label','3D model · Drag to rotate, wheel or pinch to zoom')
  box.prepend(canvas)
  controls=new OrbitControls(camera,canvas)
  controls.target.copy(center)
  controls.minDistance=radius*.28;controls.maxDistance=fit*4
  controls.update()
  const draw=()=>renderer.render(scene,camera)
  controls.addEventListener('change',draw)
  function resize(){
   const w=canvas.clientWidth,h=canvas.clientHeight
   if(!w||!h)return
   renderer.setPixelRatio(Math.min(devicePixelRatio,2))
   renderer.setSize(w,h,false)
   camera.aspect=w/h
   camera.updateProjectionMatrix()
   draw()
  }
  observer=new ResizeObserver(resize);observer.observe(canvas);resize()
  hint.textContent='Drag to rotate · Wheel or pinch to zoom · Right-drag to pan'
  function button(label,action){
   const b=el('button',label);b.onclick=()=>{action();controls.update();draw()};tools.append(b)
  }
  function zoom(factor){
   camera.position.sub(controls.target).multiplyScalar(factor).add(controls.target)
  }
  button('Zoom −',()=>zoom(1.25))
  button('Zoom +',()=>zoom(.8))
  for(const [name,angle] of [['Front',0],['Side',Math.PI/2],['Back',Math.PI]]){
   button(name,()=>{controls.target.copy(center);eye(heading+angle,Math.PI/2,fit)})
  }
  button('Reset view',()=>{controls.target.copy(center);eye(heading+.72,1.43,fit)})
  if(moving){
   const slider=el('input'),readout=el('small'),play=el('button','Play motion')
   let index=0,started,subject=0
   slider.type='range';slider.min='0';slider.max=String(sample.poses.length-1);slider.value='0'
   slider.setAttribute('aria-label','Motion test time')
   slider.style.cssText='width:100%;padding:0;display:block;min-height:28px'
   function pose(i){
    index=i;slider.value=String(i)
    const row=sample.poses[i][subject]
    if(!row){readout.textContent='Actor absent at '+(i/10).toFixed(1)+' s';model.rig.group.visible=false;draw();return}
    model.rig.group.visible=true
    const copy=row.slice()
    heading=row[9]
    copy[2]=rows[0][2];copy[4]=rows[0][4]
    model.rig.paint([copy])
    readout.textContent='Nearby player test · '+(i/10).toFixed(1)+' s · '+Math.hypot(row[2]-near.x,row[4]-near.z).toFixed(1)+' m from player'
    draw()
   }
   function pause(){
    cancelAnimationFrame(animation);animation=null;play.textContent='Play motion'
   }
   function tick(now){
    const i=Math.min(sample.poses.length-1,Math.floor((now-started)/100))
    if(i!==index)pose(i)
    if(index===sample.poses.length-1)pause()
    else animation=requestAnimationFrame(tick)
   }
   slider.oninput=()=>{pause();pose(Number(slider.value))}
   play.onclick=()=>{
    if(animation)return pause()
    if(index===sample.poses.length-1)pose(0)
    play.textContent='Pause motion'
    started=performance.now()-index*100
    animation=requestAnimationFrame(tick)
   }
   if(rows.length>1)button('Next actor',()=>{subject=(subject+1)%rows.length;pose(index)})
   tools.append(play);box.append(slider,readout);pose(0)
  }
 }catch(error){
  if(cancelled)return
  closeStudy()
  host.append(el('small','Interactive model unavailable · '+error.message))
 }
 if(draft.picture||before){
  const details=el('details')
  details.append(el('summary',model?'Review images':'Saved images'))
  for(const [label,url] of [['Before',before],['Draft',draft.picture]]){
   if(!url)continue
   const img=el('img');img.src=url;img.alt=label;img.style.width='100%'
   details.append(el('small',label),img)
  }
  details.open=!model
  host.append(details)
 }
}

return {detailMap,thumbnail,inspectModel,closeStudy}
}
