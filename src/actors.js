import * as T from 'three'
import {clone} from 'three/addons/utils/SkeletonUtils.js'
import {skinnedContacts} from '@rb/halo/skinned-contacts'
import {supportGait} from '@rb/arcade/support-gait'

export function actorLayer(resolveAsset,group,offset,shadow){
 const pool=[]
 let size,template
 function spawn(){
  const asset=template||resolveAsset()
  if(!asset)throw Error('Model unavailable')
  if(!template){template=asset;template.users++}
  size=asset.size
  const body=clone(asset.scene)
  const {direction,cycle,supports=[]}=body.getObjectByName('Rig').userData
  body.updateMatrixWorld(true)
  const joints=[],skins=[]
  const probe=skinnedContacts(body,{floor:asset.ground,height:size.y})
  const {cell}=probe
  body.traverse(node=>{
   if(node.isSkinnedMesh){
    node.castShadow=node.receiveShadow=true
    skins.push(node.skeleton)
   }
   if(!node.isBone)return
   const i=Number(node.name.slice(5))*2
   const axis=new T.Vector3(0,0,1).applyQuaternion(node.getWorldQuaternion(new T.Quaternion()).invert())
   joints.push({id:i/2,node,axis,rest:node.quaternion.clone(),pivot:node.getWorldPosition(new T.Vector3()),swing:cycle[i],flex:cycle[i+1]})
  })
  if(!skins.length||!joints.length||joints.some(j=>![j.swing,j.flex].every(Number.isFinite)))throw Error('Invalid skeleton')
  group.add(body)
  const shade=shadow?.(0,0,size.x*1.02,size.z*1.45)
  if(shade)body.add(shade)
  if(shadow)for(const contact of probe.groups){
   contact.spot=shadow(0,0,cell*3.6,cell*2.8)
   body.add(contact.spot)
  }
  const stride=8/Math.max(1,Math.round(8/(size.y*.54)))
  const legs=[]
  for(let i=0;i<supports.length;i+=4){
   const [upper,lower,foot]=supports.slice(i,i+3).map(id=>joints.find(j=>j.id===id))
   const a=lower.pivot.clone().sub(upper.pivot),b=foot.pivot.clone().sub(lower.pivot)
   legs.push({upper,lower,foot,a,b,phase:supports[i+3]})
  }
  const gait=legs.length?supportGait(legs,{height:size.y,direction,stride}):null
  function rotate(j,angle){
   j.node.quaternion.copy(j.rest)
   j.node.rotateOnAxis(j.axis,angle)
  }
  return {body,skins,pose([,,x,,z,odo,posture,weight,swing,yaw,lift]){
   body.position.set(x,-asset.ground,z+offset)
   body.rotation.y=yaw+direction*Math.PI/2
   for(const j of joints){
    j.node.quaternion.copy(j.rest)
    const delta=swing*j.swing+lift*j.flex
    j.node.rotateOnAxis(j.axis,.18*Math.tanh(delta/.22))
   }
   if(gait){
    const poses=gait(odo-1,weight-1,posture-1)
    for(const [i,l] of legs.entries()){
     rotate(l.upper,poses[i].upper)
     rotate(l.lower,poses[i].lower)
     rotate(l.foot,poses[i].foot)
    }
   }
   const floor=probe.measure()
   body.position.y=-floor
   if(shade)shade.position.y=floor+.009
   if(shadow)for(const {spot,point} of probe.groups){
    spot.position.copy(point)
    const y=point.y
    spot.position.y=floor+.013
    spot.visible=y-floor<cell*.82
   }
  }}
 }
 return {group,paint(rows){
  if(rows.length>8||rows.some(r=>r[0]!=='actor'))throw Error('Invalid actor frame')
  for(const item of pool)item.body.visible=false
  return rows.map((r,i)=>{
   const item=pool[i]??=spawn()
   item.body.visible=true
   item.pose(r)
   return ['actor',r[1],r[2],size.y/2,r[4],size.z,size.y,size.x,0,r[9],0]
  })
 },dispose(){
  group.removeFromParent()
  if(template)template.users--
  for(const item of pool)for(const skin of item.skins)skin.dispose()
 }}
}
