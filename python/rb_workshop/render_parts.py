"""Blender studio view of already validated guest drawing commands."""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Vector,Euler

folder=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
if (folder/'surface.png').exists():
    image=bpy.data.images.load(str(folder/'surface.png'))
    image.scale(64,64)
    pixels=list(image.pixels)
    levels=[sum(pixels[i:i+3])/3 for i in range(0,len(pixels),4)]
    avg=sum(levels)/len(levels)
    spread=max(.001,(sum((v-avg)**2 for v in levels)/len(levels))**.5)
    # Suppress tile seams by tapering contrast along the outermost texels.
    def detail(i,v):
        x,y=i%64,i//64
        weight=min(1,x/4,y/4,(63-x)/4,(63-y)/4)
        return round(215+weight*max(-58,min(40,25*(v-avg)/spread)))
    (folder/'surface.bin').write_bytes(bytes(detail(i,v) for i,v in enumerate(levels)))
    sys.exit(0)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=4
scene.cycles.use_denoising=True
scene.render.resolution_x=640
scene.render.resolution_y=480
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(folder/'render.png')
scene.world=bpy.data.worlds.new('Studio')
scene.world.color=(.6,.67,.74)
colors={}
points=[]
def loft(profile):
    n=32
    verts,faces=[],[]
    for j,ring in enumerate(profile):
        y,w,d,x,z=(ring+[ring[1]]*(len(ring)==2)+[0,0])[:5]
        for i in range(n):
            a=math.tau*i/n
            verts.append((x+w*.5*math.sin(a),-z-d*.5*math.cos(a),y-.5))
            if j:
                k=(j-1)*n+i
                m=(j-1)*n+(i+1)%n
                faces.append((k,m,m+n,k+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    mesh=bpy.data.meshes.new('Profile')
    mesh.from_pydata(verts,[],faces)
    for face in mesh.polygons:
        face.use_smooth=face.index<len(faces)-2
    obj=bpy.data.objects.new('Profile',mesh)
    bpy.context.collection.objects.link(obj)
    return obj

for kind,color,x,y,z,w,h,d,rx,ry,rz in json.loads((folder/'parts.json').read_text()):
    if isinstance(kind,list): obj=loft(kind)
    elif kind=='ball': bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=9,radius=.5)
    elif kind=='box': bpy.ops.mesh.primitive_cube_add(size=1)
    elif kind=='cylinder': bpy.ops.mesh.primitive_cylinder_add(vertices=14,radius=.5,depth=1)
    else: bpy.ops.mesh.primitive_cone_add(vertices=9,radius1=.5,depth=1)
    if not isinstance(kind,list): obj=bpy.context.object
    obj.location=(x,-z,y)
    obj.scale=(w,d,h)
    # Three intrinsic XYZ becomes extrinsic YZX under (x, y, z) -> (x, -z, y).
    # Blender interprets the assigned values in the object's current rotation mode.
    obj.rotation_mode='YZX'
    obj.rotation_euler=Euler((rx,-rz,ry),'YZX')
    if color not in colors:
        mat=bpy.data.materials.new(color)
        mat.diffuse_color=tuple((int(color[i:i+2],16)/255)**2.2 for i in (1,3,5))+(1,)
        colors[color]=mat
    obj.data.materials.append(colors[color])
    bpy.context.view_layer.update()
    points.extend(obj.matrix_world@Vector(p) for p in obj.bound_box)
center=Vector([(min(axis)+max(axis))/2 for axis in zip(*points)])
bpy.ops.object.light_add(type='AREA',location=center+Vector((3,-4,6)))
light=bpy.context.object
light.data.energy=680
light.data.size=5
light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=center+Vector((-5,-10,4)))
camera=scene.camera=bpy.context.object
camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
bpy.context.view_layer.update()
inv=camera.matrix_world.inverted()
camera.data.ortho_scale=max(.1,max(max(abs(q.x),abs(q.y)*4/3) for q in (inv@p for p in points))*2.15)
bpy.ops.render.render(write_still=True)
if (folder/'alternate').exists():
    camera.location=center+Vector((8,5,2))
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    inv=camera.matrix_world.inverted()
    camera.data.ortho_scale=max(.1,max(max(abs(q.x),abs(q.y)*4/3) for q in (inv@p for p in points))*2.15)
    scene.render.filepath=str(folder/'alternate.png')
    bpy.ops.render.render(write_still=True)
