"""Fit an articulated subject from complementary profile and frontal studies."""
from pathlib import Path
import hashlib, json, subprocess, io

root=Path(__file__).resolve().parent

class SurfaceError(ValueError):
    """A candidate failed during surface creation or export."""

def validate_export(data):
    from PIL import Image
    if data[:4]!=b'glTF' or len(data)>3000000 or int.from_bytes(data[8:12],'little')!=len(data):
        raise ValueError('model budget or header')
    end=20+int.from_bytes(data[12:16],'little')
    document=json.loads(data[20:end])
    parts=[part for mesh in document['meshes'] for part in mesh['primitives']]
    if (len(parts)!=1 or len(document.get('images',[]))!=1 or not document.get('skins')
        or not {'NORMAL','TEXCOORD_0','JOINTS_0','WEIGHTS_0'}<=parts[0]['attributes'].keys()):
        raise ValueError('incomplete baked mesh')
    color=document['materials'][parts[0]['material']]['pbrMetallicRoughness']['baseColorTexture']
    if document['textures'][color['index']]['source']!=0: raise ValueError('unbound atlas')
    view=document['bufferViews'][document['images'][0]['bufferView']]
    start=end+8+view.get('byteOffset',0)
    with Image.open(io.BytesIO(data[start:start+view['byteLength']])) as image:
        lo,hi=image.convert('L').getextrema()
        if lo==hi: raise ValueError('blank atlas')

def profile(work,prompt,portrait,*,concept):
    (work/'front.png').write_bytes(concept(('Single centered photographic head portrait looking DIRECTLY AT CAMERA, straight on, both eyes visible, entire face from ears to chin, white background, soft neutral light. '+portrait)[:800]))
    from PIL import Image
    import numpy as np
    from scipy import ndimage as nd
    image=Image.open(io.BytesIO(concept(('Orthographic photographic side profile, facing LEFT, entire single subject visible from head to feet, standing tall on all feet, fully extended legs, torso parallel to ground, neutral bind pose, feet planted, near legs aligned exactly over far legs. Pure solid white background, no shadows, no ground, no labels, soft diffuse light. '+prompt)[:800]))).convert('RGB')
    rgb=np.asarray(image,dtype=float)
    bg=np.median(np.vstack([rgb[0],rgb[-1],rgb[:,0],rgb[:,-1]]),axis=0)
    silhouette=nd.binary_closing(np.linalg.norm(rgb-bg,axis=2)>36,iterations=2)
    labels,n=nd.label(nd.binary_opening(silhouette,iterations=2))
    if not n: raise ValueError('empty silhouette')
    mask=labels==np.argmax(np.bincount(labels.ravel())[1:])+1
    y,x=np.where(mask)
    if min(np.ptp(x),np.ptp(y))<90 or mask.mean()>.73: raise ValueError('unclear silhouette')
    crop=np.s_[y.min():y.max()+1,x.min():x.max()+1]
    mask=mask[crop]
    rgb=rgb[crop]
    Image.fromarray(np.where(mask[:,:,None],rgb,255).astype('uint8')).save(work/'guide.png')
    # Extend pigment across silhouette edges so filtering cannot pull in studio white.
    # The silhouette is seen edge-on from behind. Estimate pigment from
    # the interior there so one antialiased pixel cannot span a whole ridge.
    inset=nd.distance_transform_edt(np.pad(mask,1))[1:-1,1:-1]
    radius=max(2,len(mask)*.014)
    weight=np.clip(inset/radius,0,1)**2
    mass=nd.gaussian_filter(weight,radius)
    edge=nd.gaussian_filter(rgb*weight[:,:,None],(radius,radius,0))/np.maximum(mass[:,:,None],1e-9)
    fade=np.clip((inset-radius*.55)/radius,0,1)[:,:,None]
    pigment=edge*(1-fade)+rgb*fade
    nearest=nd.distance_transform_edt(~mask,return_distances=False,return_indices=True)
    Image.fromarray(pigment[tuple(nearest)].clip(0,255).astype('uint8')).save(work/'skin.jpg',quality=96)
    np.save(work/'mask.npy',mask)

def design(work,brief,*,generate):
    def obj(**fields):
        return dict(type='object',properties=fields,required=list(fields),additionalProperties=False)
    num=dict(type='number')
    bone=obj(parent=dict(type='integer'),x=num,y=num,endX=num,endY=num,depth=num,swing=num,flex=num)
    bounds=obj(left=num,top=num,right=num,bottom=num)
    leg=obj(upper=dict(type='integer'),lower=dict(type='integer'),foot=dict(type='integer'),phase=num)
    schema=obj(profileHead=bounds,portraitHead=bounds,legs=dict(type='array',items=leg),usable=dict(type="boolean"),problem=dict(type="string"),height=num,facingLeft=dict(type='boolean'),bones=dict(type='array',items=bone))
    rig=generate("""Image one is a full body PROFILE. Image two is the corresponding FRONT portrait. Check both for matching identity and plausible proportions, reject a turned or mismatched face. Give precise head rectangles (profileHead and portraitHead) in each image, fractions 0..1 from top left, skull including ears, snout and chin but no neck. First critically inspect the image for identity, plausible anatomy, malformed parts, ground contact and a single unobstructed profile appropriate to the brief. A strict side view is expected to hide the far legs. For bilateral limbs trace ONE representative near leg PER PAIR and give positive depth, the engine mirrors it. One visible leg for each pair is ideal. The body must be standing, not sitting or crouched. Overlap, slightly staggered feet and small shadows are normal in the image. The engine automatically cuts away shadows and far legs, retaining only traced legs below the knees. Accept those views when you can trace one near leg per pair. Reject bent-under haunches or severely crossed limbs. If malformed or ambiguous return usable=false, a concise problem and empty bones. Otherwise set usable=true, problem empty. Trace the attached cropped side-view silhouette for a Blender skeleton. Give height in meters and actual facing direction. Coordinates relative to full image, fractions 0..1 from top left. First bone along torso with parent -1. Then 6..28 bones tracing neck, head, extremities and each representative limb down to its tip. Parent is an earlier zero-based index. For each segment set signed depth from center in fractions of total height (torso 0, near limbs +0.08, far -0.08). Match image exactly. swing and flex are signed radians per unit rhythmic stride and lift, relative to parent, rotation in side plane. Use modest opposing swings at limb roots, alternating flex at lower joints, small secondary movement. No torso rotation. For each mirrored pair supply only ONE near leg with positive depth about .1, no far bones. Each weight-bearing leg must use exactly three successive bones: upper (hip/shoulder to knee), lower (knee to ankle), foot (ankle to toe). Connect them precisely, assign consistent signed depth for each leg. Provide these zero-based indices in legs and gait phase 0..1 (opposite pairs offset 0.5, stagger front and rear for walking).""",brief,schema,picture=(work/'guide.png').read_bytes(),reference=(work/'front.png').read_bytes())
    if rig['usable'] is not True: return rig
    if not .08<=rig['height']<=4 or not 2<=len(rig['bones'])<=32: raise ValueError('rig scale')
    for i,b in enumerate(rig['bones']):
        if not (b['parent']==-1 if not i else 0<=b['parent']<i) or not all(0<=b[k]<=1 for k in ('x','y','endX','endY')) or not abs(b['depth'])<=.35 or not max(abs(b['swing']),abs(b['flex']))<=.8:
            raise ValueError('invalid joint')
    for box in (rig['profileHead'],rig['portraitHead']):
        if not all(0<=box[a]<box[b]<=1 and box[b]-box[a]>.03 for a,b in [('left','right'),('top','bottom')]):
            raise ValueError('head landmarks')
    if not 1<=len(rig['legs'])<=4: raise ValueError('support count')
    seen=set()
    for leg in rig['legs']:
        ids=[leg[k] for k in ('upper','lower','foot')]
        if len(set(ids))!=3 or seen.intersection(ids) or not 0<min(ids)<=max(ids)<len(rig['bones']) or not 0<=leg['phase']<=1:
            raise ValueError('limb indices')
        seen.update(ids)
        a,b,c=[rig['bones'][i] for i in ids]
        if abs(a['depth'])<.025: raise ValueError('limb separation')
        for j,child in enumerate([b,c]):
            parent=rig['bones'][ids[j]]
            child.update(parent=ids[j],depth=a['depth'],x=parent['endX'],y=parent['endY'])
        if c['endY']<.72: raise ValueError('missing sole')
    for leg in list(rig['legs']):
        pair=dict(phase=(leg['phase']+.5)%1)
        for k in ('upper','lower','foot'):
            bone=rig['bones'][leg[k]]
            bone['depth']=max(.122,min(.24,abs(bone['depth'])*1.2))
            pair[k]=len(rig['bones'])
            rig['bones'].append(dict(bone,depth=-bone['depth'],parent=bone['parent'] if k=='upper' else pair[k]-1))
        rig['legs'].append(pair)
    if len(rig['bones'])>32: raise ValueError('skeleton budget')
    for leg in rig['legs']:
        a,b,c=[rig['bones'][leg[key]] for key in ('upper','lower','foot')]
        if min(b['y']-a['y'],c['y']-b['y'])<.075 or c['y']-a['y']<.32:
            return dict(usable=False,problem='Need a neutral standing pose with extended support limbs.')
    (work/'rig.json').write_text(json.dumps(rig))
    return rig

def build(work,rig,rework=False,*,models,blender):
    import numpy as np
    from scipy import ndimage as nd
    from skimage.measure import marching_cubes
    # Fit a rounded volume to the silhouette. Bones separate overlapping limbs in depth.
    mask=np.load(work/'mask.npy')
    h,w=mask.shape
    scale=180/max(h,w)
    m=np.pad(nd.zoom(mask,scale,order=0),2)
    # Limit the lower silhouette to the traced supports. Keep independent
    # appendages such as a tail when they have their own center line.
    yy,xx=np.indices(m.shape)
    px=(xx-2)/(m.shape[1]-5)*w/h
    py=(yy-2)/(m.shape[0]-5)
    support=np.zeros_like(m)
    distal={leg[k] for leg in rig['legs'] for k in ('lower','foot')}
    for i,bone in enumerate(rig['bones']):
        ax,ay=bone['x']*w/h,bone['y']
        dx,dy=bone['endX']*w/h-ax,bone['endY']-ay
        t=np.clip(((px-ax)*dx+(py-ay)*dy)/max(dx*dx+dy*dy,1e-7),0,1)
        radius=.102 if i in distal else .065
        support|=np.hypot(px-ax-t*dx,py-ay-t*dy)<radius
    low=py>.70
    if np.any(low&m&~support):
        m&=support|~low
        pieces,count=nd.label(m)
        if not count: raise ValueError('no body')
        m=pieces==np.argmax(np.bincount(pieces.ravel())[1:])+1
    dist=nd.distance_transform_edt(m)
    # A stalled study uses a wider medial envelope for fuller cross-sections.
    radius=nd.maximum_filter(dist,size=21 if rework else 13)
    thickness=np.sqrt(dist*(2*radius-dist))
    y,x=np.indices(m.shape)
    def influences(x,y):
        values=[]
        for b in rig['bones']:
            dx,dy=(b['endX']-b['x'])*w/h,b['endY']-b['y']
            u,v=(x-b['x'])*w/h,y-b['y']
            t=np.clip((u*dx+v*dy)/max(dx*dx+dy*dy,1e-7),0,1)
            values.append((u-t*dx)**2+(v-t*dy)**2)
        return np.asarray(values)
    depths=np.array([b['depth'] for b in rig['bones']])
    distances=influences((x-2)/(m.shape[1]-5),(y-2)/(m.shape[0]-5))
    from PIL import Image
    front=Image.open(work/'front.png').convert('RGB')
    box=rig['portraitHead']
    face=np.array(front.crop(tuple(round(box[k]*dim) for k,dim in zip(('left','top','right','bottom'),front.size*2))))
    fh,fw=face.shape[:2]
    if min(fw,fh)<55: raise ValueError('portrait resolution')
    fg=np.linalg.norm(face.astype(float)-255,axis=2)>42
    valid=nd.binary_fill_holes(nd.binary_closing(fg,iterations=3))
    if valid.mean()<.16: raise ValueError('portrait silhouette')
    # Keep the visible outline across the whole width, including concavities.
    # A single radius for each row joins separate protrusions at the crown.
    roof=nd.gaussian_filter1d(np.where(valid.any(0),valid.argmax(0),fh)/fh,max(1,fw*.018))
    roof=np.minimum(roof,.28)
    idx=nd.distance_transform_edt(~valid,return_distances=False,return_indices=True)
    Image.fromarray(face[tuple(idx)]).save(work/'portrait.jpg',quality=96)
    head=rig['profileHead']
    height=head['bottom']-head['top']
    width=height*np.clip(fw/fh,.44,1.24)
    size=int(max(max(abs(depths))*h*scale+thickness.max(),width*h*scale*.55,.31*h*scale))+3
    H=h*scale
    fy=(y-2)/(m.shape[0]-5)
    fx=(x-2)/(m.shape[1]-5)
    along=(fx-head['left'])/(head['right']-head['left'])
    if rig['facingLeft']: along=1-along
    level=(fy-head['top'])/height
    band=np.clip((along+.15)*3,0,1)*np.clip((1.05-level)*10,0,1)*np.clip((level+.05)*10,0,1)
    # Intersect the profile with the frontal silhouette. Round the cheeks
    # and keep a projecting muzzle instead of extruding a flat cutout.
    cross=nd.gaussian_filter1d(np.maximum(valid.argmax(1),valid[:,::-1].argmax(1)).astype(float),max(1,fh*.018))
    span=(.5-np.interp(level,np.linspace(0,1,fh),cross)/fw).clip(.10,.5)
    ridge=np.max(np.where(m,along,-2),axis=1)[:,None]
    rel=(ridge-along)/np.maximum(.35,ridge)
    headRadius=width*H*span*np.sqrt(np.clip(1-((rel-.48)/.49)**2,0,1))
    # Measure the body at each paired hip. Preserve hip mass where
    # the upper legs join the torso and narrow the shank above the foot.
    hipMass=np.zeros_like(fx)
    ankle=np.zeros_like(fx)
    toes=np.zeros_like(fx)
    for leg in rig['legs']:
        hip=rig['bones'][leg['upper']]
        foot=rig['bones'][leg['foot']]
        hipMass=np.maximum(hipMass,np.exp(-(((fx-hip['x'])*w/h/.205)**2+((fy-hip['y'])/.235)**2)))
        ankle=np.maximum(ankle,np.exp(-(((fx-foot['x'])*w/h/.095)**2+((fy-foot['y'])/.068)**2)))
        toes=np.maximum(toes,np.exp(-(((fx-foot['endX'])*w/h/.107)**2+((fy-foot['endY'])/.06)**2)))
    axis=np.arange(-size,size+1,dtype='f')
    field=np.full((*m.shape,len(axis)),-4,dtype='f')
    # Fuse separate near, central and far volumes instead of stretching a
    # single sheet between overlapping limbs. Blend at thick attachment sites.
    for side in (-1,0,1):
        take=np.sign(np.where(abs(depths)<.04,0,depths))==side
        if not take.any(): continue
        d=distances[take]
        best=d.min(axis=0)
        a=np.exp(-(d-best)/.0017)
        mid=np.einsum('i,ijk->jk',depths[take],a)/a.sum(axis=0)*h*scale
        excess=np.maximum(0,np.sqrt(best)-np.sqrt(distances.min(axis=0)))*h*scale
        reach=np.clip((dist-4)/9,0,1)
        mid*=1-reach*.82
        rad=thickness-(1-reach)*excess*1.8
        if side:
            split=np.clip((fy-.34)/.24,0,1)
            mid=mid*(1-split)+side*split*H*np.average(abs(depths[take]))
            rad=np.minimum(rad,dist+2+reach*6)
            # Bound each volume by the distance to its own limb. Deep
            # silhouette interiors elsewhere must not sprout extra lobes.
            radius=H*(.155-.084*np.clip((fy-.34)/.43,0,1))
            muscle=radius*radius-best*H*H
            # Keep signed distance outside each support. A zero plateau
            # leaves thin fins when neighboring fields are smoothed.
            envelope=np.where(muscle>0,np.sqrt(np.maximum(0,muscle)),radius-np.sqrt(best)*H)
            rad=np.minimum(rad,envelope)
            rad=np.minimum(rad,H*.235-abs(mid))
            rad*=1-.15*ankle+.38*toes
            rad-=band*H
        else:
            # A thick haunch used to fill the space between both legs.
            # Taper the central volume smoothly away from the spine.
            rad=np.minimum(rad,(.21+.052*hipMass)*H*np.tanh(thickness/(.18*H)))
            lower=np.clip((fy-.46)/.15,0,1)
            rad-=lower*excess*1.6
            # Below the torso keep only volume supported by a central
            # chain. Projected near/far limbs otherwise leave a third spur.
            rad=np.minimum(rad,H*(.13+.35*(1-lower)-np.sqrt(best)))
            rad=np.where(m,rad*(1-band)+headRadius*band,rad)
            mid*=1-band
        np.maximum(field,rad[:,:,None]-np.abs(axis-mid[:,:,None]),out=field)
    # Intersect the two studies before extraction. Do this only in
    # the head volume so the cut cannot run through the back or neck.
    lateral=.5+axis/(width*H)
    ceiling=np.interp(lateral,np.linspace(0,1,fw),roof)
    cut=(level[:,:,None]-ceiling)*height*H
    influence=np.clip((along+.24)/.21,0,1)
    field=np.minimum(field,cut+(1-influence[:,:,None])*(height*H*.6))
    field[~m]=-2
    field=np.maximum(-3,field)
    # Smooth the transition across the central and lateral volumes.
    field=nd.gaussian_filter(field,(1.05,1.05,.7))
    verts,faces,_,_=marching_cubes(nd.gaussian_filter(field.astype('f'),.68),.18)
    y,x,z=verts.T
    u=(x-2)/(m.shape[1]-5)
    v=(y-2)/(m.shape[0]-5)
    xyz=np.column_stack([(u-.5)*w/h,(z-size)/(scale*h),1-v])*rig['height']
    # Round out the toe using the traced ankle-to-tip direction. Keep
    # the sole flat and apply the same adjustment to the opposite foot.
    for leg in rig['legs']:
        b=rig['bones'][leg['foot']]
        length=(b['endX']-b['x'])*w/h
        near=(u-b['endX'])*w/h
        region=np.exp(-((near/.105)**2+((v-b['endY'])/.064)**2))*(xyz[:,1]*b['depth']>0)
        xyz[:,0]+=np.sign(length)*region*rig['height']*.036
    d=influences(u,v)+(depths[:,None]-xyz[:,1]/rig['height'])**2
    # Bring the planted ends of each support to one ground plane.
    for leg in rig['legs']:
        foot=rig['bones'][leg['foot']]
        maskFoot=(np.abs(u-foot['endX'])*w/h<.16)&(v>.72)
        if not np.any(maskFoot): raise ValueError('unconnected foot')
        rise=xyz[maskFoot,2].min()
        if rise>.14*rig['height']: raise ValueError('raised stance')
        xyz[:,2]-=rise*np.clip((v-.58)/.28,0,1)*np.clip((.27-np.abs(u-foot['endX'])*w/h)/.1,0,1)
    # Bind the underside between the hips to the spine even when the
    # nearest line segment happens to be a knee. Blend at the shoulder.
    spine=rig['bones'][0]
    hip=min(spine['x'],spine['endX'])
    span=max(.001,abs(spine['x']-spine['endX']))
    middle=np.clip((u-hip)/span,0,1)
    inset=np.minimum(middle,1-middle)*span*w/h
    torso=np.clip((inset-.07)/.12,0,1)*np.clip((.64-v)/.12,0,1)
    d[0]*=1-torso
    for leg in rig['legs']:
        for name in ('upper','lower','foot'):
            d[leg[name]]+=torso*.05
    a=np.exp(-(d-d.min(axis=0))/.0032).T
    ids=np.argsort(-a,axis=1)[:,:4]
    coeff=np.take_along_axis(a,ids,axis=1)
    np.savez(work/'mesh.npz',xyz=xyz,faces=faces,uv=np.column_stack([u,1-v]),ids=ids,
             weights=coeff/coeff.sum(axis=1)[:,None],aspect=w/h,headWidth=width)
    try:
        subprocess.run([blender,'--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
                        '--python',str(root/'skin.py'),'--',str(work)],check=True,timeout=85)
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as error:
        raise SurfaceError('Blender could not finish the surface or skeleton') from error
    try:
        data=(work/'actor.glb').read_bytes()
        validate_export(data)
    except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
        raise SurfaceError('Incomplete mesh, skin or embedded texture') from error
    key=hashlib.sha256(data).hexdigest()
    models.mkdir(exist_ok=True)
    (models/(key+'.glb')).write_bytes(data)
    return 'rig:'+key
