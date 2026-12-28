import moderngl as gl
import gzip,base64,re,sys,json
from pathlib import Path
import numpy as np
from PIL import Image
from math import sin,cos,pi
p=Path(__file__).parent
page=Path(sys.argv[1]).read_text(encoding="utf8")
parts=json.loads(page.split("const parts=")[1].split(";")[0])
ctx=gl.create_standalone_context()
prog=ctx.program(vertex_shader=(p/"assembly.vert").read_text(),fragment_shader=(p/"assembly.frag").read_text())
width,height=950,720
fbo=ctx.simple_framebuffer((width,height))
fbo.use()
ctx.enable(gl.DEPTH_TEST|gl.CULL_FACE)
for v in "CS":
 raw=gzip.decompress(base64.b64decode(page.split('id="data'+v+'" type="application/octet-stream">')[1].split('<')[0]))
 a=np.frombuffer(raw,dtype=np.uint8).reshape(-1,16)
 vals=np.column_stack([a[:,0:6].copy().view('<i2'),a[:,6:9].view('i1')/127.,a[:,9],a[:,10:13]/255.,a[:,13:15]]).astype('f4')
 buf=ctx.buffer(vals)
 vao=ctx.vertex_array(prog,[(buf,"3f 3f 1f 3f 2f","pos","norm","groupID","rgb","ids")])
 for mode,yaw,pitch,split,vis in [('hero',-.44,.70,0,[1]*7),('split',-.44,.50,1,[1]*7),('wires',pi,-pi/2,0,[0,0,1,0,0,0,0]),('top',0,pi/2,0,[1]*7)]:
  sx,cx,sz,cz=sin(yaw),cos(yaw),sin(pitch),cos(pitch)
  eye=(sx*cz,-cx*cz,sz)
  right=(cx,sx,0)
  up=(-sx*sz,cx*sz,cz)
  off=[i*split for i in [-31,-21,1,24,42,68,92]]
  plane=np.array([[x,y,z+off[g]]for _,g,l,b,t,r,d,q in parts[v] if vis[g] for x in (l,r) for y in (b,d) for z in (t,q)])@np.array([right,up]).T
  dist=plane.max(axis=0)-plane.min(axis=0)
  k=min(np.array([width,height])/(dist+1))*.89
  for key,val in dict(visible=vis,offset=off,eye=eye,rightAxis=right,upAxis=up,center=(plane.max(axis=0)+plane.min(axis=0))/2,factor=[2*k/width,2*k/height],selected=0).items():prog[key].value=val
  for pick in [0,1]:
   fbo.clear(.97,.98,.95) if not pick else fbo.clear()
   prog['pick'].value=pick
   vao.render()
   out=fbo.read(components=3,alignment=1)
   if pick:
    ids=np.frombuffer(out,dtype='u1')[::3]
    assert 1<=ids.max()<=len(parts[v])
    print(v,mode,"occupied",round(np.count_nonzero(ids)/len(ids)*100,2),"percent",len(set(ids)),"part IDs")
   else:
    Image.frombytes("RGB",(width,height),out,"raw","RGB",0,-1).save(p/(v+mode+".png"))
