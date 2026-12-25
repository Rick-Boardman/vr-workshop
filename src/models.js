import * as T from 'three'
import {actorLayer} from './actors.js'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'


// Only fixed-pipeline, content-addressed local models can enter the scene.
export const rigged=s=>typeof s==='string'&&/^rig:[a-f0-9]{64}$/.test(s)
export function modelLibrary({url,legacy}){
const assets=new Map()
async function prepare(surface){
 if(!rigged(surface)||assets.has(surface))return
 const key=surface.slice(4)
 const response=await fetch(url(key))
 if(!response.ok)throw Error('Local model unavailable')
 const bytes=await response.arrayBuffer()
 if(bytes.byteLength>3000000)throw Error('Model exceeds budget')
 const hash=await crypto.subtle.digest('SHA-256',bytes)
 if(Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')!==key)throw Error('Model changed')
 const {scene}=await new GLTFLoader().parseAsync(bytes,'')
 const rig=scene.getObjectByName('Rig')
 if(!rig||!Array.isArray(rig.userData.cycle)||rig.userData.cycle.length>64)throw Error('Missing skeleton')
 // Compatibility only for old, two-material saves.
 if(!rig.userData.surfaceVersion)legacy?.(scene,rig.userData.direction)
 const bounds=new T.Box3().setFromObject(scene)
 const size=bounds.getSize(new T.Vector3())
 if(![size.x,size.y,size.z].every(n=>n>0&&n<=9))throw Error('Model outside stage limits')
 assets.set(surface,{scene,size,ground:bounds.min.y,users:0})
 // Keep a bounded set of recent previews and never evict a live skeleton.
 for(const [id,old] of assets){
  if(assets.size<=8)break
  if(old.users||id===surface)continue
  old.scene.traverse(node=>{
   if(!node.isMesh)return
   node.geometry.dispose()
   node.material.map?.dispose()
   node.material.dispose()
  })
  assets.delete(id)
 }
}

function actors(surface,group,offset=0,shadow){
 return actorLayer(()=>assets.get(surface),group,offset,shadow)
}
return {actors,rigged,prepare}
}
