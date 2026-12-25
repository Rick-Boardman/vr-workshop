"""Trusted Blender worker. Only numeric mesh data, a local texture and joint values enter."""
import bpy, json, sys, numpy as np
from pathlib import Path
work=Path(sys.argv[-1])
rig=json.loads((work/'rig.json').read_text())
data=np.load(work/'mesh.npz')
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new('Sculpt')
mesh.from_pydata(data['xyz'].tolist(),[],data['faces'].tolist())
mesh.update()
obj=bpy.data.objects.new('Subject',mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')
uv=mesh.uv_layers.new()
index=np.empty(len(mesh.loops),dtype=np.int32)
mesh.loops.foreach_get('vertex_index',index)
uv.data.foreach_set('uv',data['uv'][index].astype('f').ravel())
mat=bpy.data.materials.new('Pigment')
mat.use_nodes=True
tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
tex.image=bpy.data.images.load(str(work/'skin.jpg'))
tex.extension='EXTEND'
shader=mat.node_tree.nodes.get('Principled BSDF')
mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
shader.inputs['Roughness'].default_value=.82
mesh.materials.append(mat)
groups=[obj.vertex_groups.new(name='joint'+str(i)) for i in range(len(rig['bones']))]
for i,(ids,weights) in enumerate(zip(data['ids'],data['weights'])):
    for j,weight in zip(ids,weights):
        if weight>.0001: groups[j].add([i],float(weight),'REPLACE')
smooth=obj.modifiers.new('Relax','SMOOTH')
smooth.iterations=4
smooth.factor=.6
bpy.ops.object.modifier_apply(modifier=smooth.name)
reduce=obj.modifiers.new('Budget','DECIMATE')
reduce.ratio=min(1,24000/len(mesh.polygons))
bpy.ops.object.modifier_apply(modifier=reduce.name)
bpy.ops.object.shade_smooth()
# Project both studies onto the same surface, then bake their continuous
# blend into a single UV atlas. The consumer needs only standard glTF PBR.
head=rig['profileHead']
sign=-1 if rig['facingLeft'] else 1
coords=np.array([v.co[:] for v in mesh.vertices])/rig['height']
u=coords[:,0]/float(data['aspect'])+.5
v=(1-coords[:,2]-head['top'])/(head['bottom']-head['top'])
forward=(u-head['left'])/(head['right']-head['left'])
if sign<0: forward=1-forward
lateral=coords[:,1]/float(data['headWidth'])
def ramp(x,lo,hi):
    t=np.clip((x-lo)/(hi-lo),0,1)
    return t*t*(3-2*t)
# Keep the profile on the flanks even on a narrow or tapered surface.
normals=np.array([vert.normal[:] for vert in mesh.vertices])
facing=normals[:,0]*sign
front=ramp(facing,-.12,.52)
mix=ramp(forward,.10,.46)*(1-ramp(abs(lateral),.37,.495))*ramp(v,-.04,.055)*(1-ramp(v,.89,1.03))
mix*=np.maximum(front,1-ramp(abs(lateral),.24,.39))
if np.count_nonzero(mix>.8)<12: raise ValueError('portrait registration')
frontUV=np.column_stack([np.clip(.5+sign*lateral,.005,.995),np.clip(1-v,.005,.995)])
idx=np.empty(len(mesh.loops),dtype=np.int32)
mesh.loops.foreach_get('vertex_index',idx)
mesh.uv_layers.active.name='Profile'
def channel(name,values):
    layer=mesh.uv_layers.new(name=name)
    layer.data.foreach_set('uv',values[idx].astype('f').ravel())
channel('Front',frontUV)
channel('Blend',np.column_stack([mix,mix]))
atlas=mesh.uv_layers.new(name='Atlas')
mesh.uv_layers.active=atlas
atlas.active_render=True
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=.78,island_margin=.004,margin_method='FRACTION')
bpy.ops.object.mode_set(mode='OBJECT')
nodes=mat.node_tree.nodes
link=mat.node_tree.links.new
def uvmap(name):
    node=nodes.new('ShaderNodeUVMap')
    node.uv_map=name
    return node.outputs[0]
portrait=nodes.new('ShaderNodeTexImage')
portrait.image=bpy.data.images.load(str(work/'portrait.jpg'))
portrait.extension='EXTEND'
link(uvmap('Profile'),tex.inputs[0])
link(uvmap('Front'),portrait.inputs[0])
blend=nodes.new('ShaderNodeMixRGB')
factor=nodes.new('ShaderNodeSeparateXYZ')
link(uvmap('Blend'),factor.inputs[0])
link(factor.outputs[0],blend.inputs[0])
link(tex.outputs[0],blend.inputs[1])
link(portrait.outputs[0],blend.inputs[2])
emit=nodes.new('ShaderNodeEmission')
link(blend.outputs[0],emit.inputs[0])
link(emit.outputs[0],nodes.get('Material Output').inputs['Surface'])
target=nodes.new('ShaderNodeTexImage')
image=bpy.data.images.new('Surface',width=2048,height=2048,alpha=False)
target.image=image
nodes.active=target
bpy.context.scene.render.engine='CYCLES'
bpy.context.scene.cycles.samples=1
if 'FINISHED' not in bpy.ops.object.bake(type='EMIT',margin=5,margin_type='EXTEND',uv_layer='Atlas'):
    raise ValueError('surface bake')
image.file_format='JPEG'
image.filepath_raw=str(work/'surface.jpg')
image.save()
for name in ('Profile','Front','Blend'):
    mesh.uv_layers.remove(mesh.uv_layers[name])
nodes.clear()
shader=nodes.new('ShaderNodeBsdfPrincipled')
shader.inputs['Roughness'].default_value=.82
texture=nodes.new('ShaderNodeTexImage')
texture.image=bpy.data.images.load(str(work/'surface.jpg'))
link(texture.outputs[0],shader.inputs['Base Color'])
link(shader.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
arm=bpy.data.armatures.new('Chain')
skel=bpy.data.objects.new('Rig',arm)
bpy.context.collection.objects.link(skel)
bpy.context.view_layer.objects.active=skel
obj.select_set(False)
skel.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bones=[]
for i,b in enumerate(rig['bones']):
    bone=arm.edit_bones.new('joint'+str(i))
    def point(x,y):
        return ((x-.5)*float(data['aspect'])*rig['height'],b['depth']*rig['height'],(1-y)*rig['height'])
    bone.head=point(b['x'],b['y'])
    bone.tail=point(b['endX'],b['endY'])
    if bone.length<.0001: raise ValueError('zero length bone')
    if i: bone.parent=bones[b['parent']]
    bones.append(bone)
bpy.ops.object.mode_set(mode='OBJECT')
obj.parent=skel
obj.modifiers.new('Pose','ARMATURE').object=skel
skel['surfaceVersion']=2
skel['direction']=1 if rig['facingLeft'] else -1
skel['supports']=[float(leg[k]) for leg in rig['legs'] for k in ('upper','lower','foot','phase')]
skel['cycle']=[n for b in rig['bones'] for n in (float(b['swing']),float(b['flex']))]
bpy.ops.export_scene.gltf(filepath=str(work/'actor.glb'),export_format='GLB',export_extras=True,export_animations=False)
