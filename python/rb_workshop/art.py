"""Bounded render operations. Never execute a model-authored script or workflow on the host."""
import json,math,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

root=Path(__file__).resolve().parent
def concept(prompt,*,container):
    if not isinstance(prompt,str) or not 1<=len(prompt)<=800: raise ValueError('reference prompt')
    worker=(root/'comfy_reference.py').read_text(encoding='utf8')
    image=subprocess.run(['podman','exec','-i',container,'python','-c',worker],
                         input=prompt.encode(),capture_output=True,check=True,timeout=200).stdout
    if not image.startswith(b'\x89PNG'): raise RuntimeError('ComfyUI reference unavailable')
    return image

def surface(prompt,*,concept,scratch,blender):
    """Bake a small repeating luminance texture into the saved design."""
    import base64
    pixels=concept('Seamless fine material sample, edge-to-edge, flat orthographic scan, even light, no object, lettering or borders. '+prompt[:600])
    with TemporaryDirectory(dir=scratch,prefix='workshop-material-') as folder:
        path=Path(folder)
        (path/'surface.png').write_bytes(pixels)

        subprocess.run([str(blender),'--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
                        '--python',str(root/'render_parts.py'),'--',folder],capture_output=True,timeout=65,check=True)
        return base64.b64encode((path/'surface.bin').read_bytes()).decode('ascii')

def render(rows,alternate=False,*,scratch,blender,bounds):
    if not isinstance(rows,list) or not 1<=len(rows)<=160: raise ValueError('parts')
    sections=0
    for row in rows:
        if not isinstance(row,list) or len(row)!=11: raise ValueError('part')
        shape=row[0]
        if isinstance(shape,list):
            sections+=len(shape)
            if not 2<=len(shape)<=20 or sections>240: raise ValueError('mesh budget')
            prior=-1
            for ring in shape:
                if (not isinstance(ring,list) or not 2<=len(ring)<=5 or
                    any(type(v) not in (int,float) or not math.isfinite(v) for v in ring)):
                    raise ValueError('mesh section')
                y,w,d,x,z=(ring+[ring[1]]*(len(ring)==2)+[0,0])[:5]
                if not (prior<y<=1 and y>=0 and 0<w<=1-2*abs(x)+1e-12 and 0<d<=1-2*abs(z)+1e-12):
                    raise ValueError('mesh bounds')
                prior=y
            if shape[0][0]!=0 or prior!=1: raise ValueError('mesh extent')
        if (not isinstance(shape,list) and shape not in ('box','ball','cone','cylinder')
            or not isinstance(row[1],str) or len(row[1])!=7 or row[1][0]!='#'
            or any(c not in '0123456789abcdefABCDEF' for c in row[1][1:])
            or any(type(n) not in (int,float) or not math.isfinite(n) or abs(n)>1000 for n in row[2:])
            or any(not 0<n<=9 for n in row[5:8]) or any(not lo<=v<=hi for (lo,hi),v in zip(bounds,row[2:5]))):
            raise ValueError('invalid part')

    with TemporaryDirectory(dir=scratch,prefix='workshop-render-') as folder:
        path=Path(folder)
        (path/'parts.json').write_text(json.dumps(rows),encoding='utf8')
        if alternate: (path/'alternate').touch()
        subprocess.run([str(blender),'--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
                        '--python',str(root/'render_parts.py'),'--',folder],capture_output=True,timeout=65,check=True)
        first=(path/'render.png').read_bytes()
        return [first,(path/'alternate.png').read_bytes()] if alternate else first
