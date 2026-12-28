"""Offscreen orthographic z-buffer. Compare visible external soldermask, not internal copper.
Requires moderngl, glcontext and Pillow. Reuses the exact assembly preview shader and package.
"""
from pathlib import Path
import sys,json,re,base64,gzip,csv
import numpy as np
from math import pi,sin,cos
HERE=Path(__file__).resolve().parent.parent
sys.path.append(str(HERE.parent.parent/'_work'/'sgl'/'mech'/'gltest'))
import moderngl as gl
from PIL import Image
def run():
    page=(HERE/'装配透视.html').read_text(encoding='utf8')
    index=json.loads(page.split("const parts=")[1].split(";")[0])
    def shader(stage):
        code=page.split('const '+stage+'="#version 300 es\\n"+',1)[1].split('.join("\\n")',1)[0]
        return '#version 300 es\n'+'\n'.join(json.loads(code))
    ctx=gl.create_standalone_context()
    program=ctx.program(vertex_shader=shader('vs'),fragment_shader=shader('fs'))
    ctx.enable(gl.DEPTH_TEST|gl.CULL_FACE)
    width,height=1024,768
    fbo=ctx.simple_framebuffer((width*2,height))
    fbo.use()
    rows=[]
    views=[('正俯',0,pi/2,[]),('前左',-.44,.7,[]),('前右',.58,.66,[]),('后右',2.11,.54,[]),('右侧接口',pi/2,.005,[]),('后沿接口',pi,.005,[]),('正底',pi,-pi/2,[]),('假设透明定位板',-.44,.7,['定位板']),('假设透明底盒',pi,-pi/2,['底板']),('掀开面盖',-.38,1.1,['层4','层5','层6'])]
    for v in "CS":
        data=gzip.decompress(base64.b64decode(page.split('id="data'+v+'" type="application/octet-stream">')[1].split('<')[0]))
        packed=np.frombuffer(data,dtype=np.uint8).reshape(-1,16)
        ids={a[0]:i+1 for i,a in enumerate(index[v])}
        items=np.column_stack([packed[:,0:6].copy().view('<i2'),packed[:,6:9].view('i1')/127.,packed[:,9],packed[:,10:13]/255.,packed[:,13:15]]).astype('f4')
        wi=items[:,-1]==ids['主板']
        si=items[:,-1]==ids['PCB线框']
        shaderdata=ctx.buffer(items)
        vao=ctx.vertex_array(program,[(shaderdata,"3f 3f 1f 3f 2f","pos","norm","groupID","rgb","ids")])
        for name,yaw,pitch,omit in views:
            sx,cx,sz,cz=sin(yaw),cos(yaw),sin(pitch),cos(pitch)
            eye=(sx*cz,-cx*cz,sz);right=(cx,sx,0);up=(-sx*sz,cx*sz,cz)
            ignored=[i+1 for i,(key,g,*_)in enumerate(index[v]) if key in omit or '层'+str(g) in omit]
            a=items[~np.isin(items[:,-1],ignored)]
            b=a.copy()
            b[b[:,-1]==ids['主板'],7:10]=[.068,.391,.248]
            b[b[:,-1]==ids['PCB线框'],7:10]=[.946,.963,.894]
            plane=np.array([[x,y,z] for i,(_,g,l,bm,t,r,d,q) in enumerate(index[v]) if i+1 not in ignored for x in (l,r)for y in (bm,d)for z in (t,q)])@np.array([right,up]).T
            dist=plane.max(axis=0)-plane.min(axis=0)
            k=min(np.array([width,height])/(dist+1))*.92
            for key,val in dict(visible=[1]*7,offset=[0]*7,eye=eye,rightAxis=right,upAxis=up,center=(plane.max(axis=0)+plane.min(axis=0))/2,factor=[2*k/width,2*k/height],selected=0).items():program[key].value=val
            fbo.clear()
            ctx.viewport=(0,0,width,height)
            program['pick'].value=1
            shaderdata.write(a);vao.render(vertices=len(a))
            out=fbo.read(viewport=(0,0,width,height),components=3,alignment=1)
            pix=np.frombuffer(out,dtype='u1')[::3]
            total=np.count_nonzero(pix);green=(pix==ids['主板']).sum();silk=(pix==ids['PCB线框']).sum()
            fraction=100*(green+silk)/total
            rows.append((v,name,total,green,silk,round(fraction,4)))
            print(rows[-1],flush=True)
            if v=='S' and name in ('前左','右侧接口','掀开面盖','假设透明底盒'):
                fbo.clear(.967,.968,.948)
                program['pick'].value=0
                for side,u in enumerate([a,b]):
                    ctx.viewport=(side*width,0,width,height)
                    shaderdata.write(u);vao.render(vertices=len(u))
                read=fbo.read(components=3,alignment=1)
                Image.frombytes('RGB',(2*width,height),read,'raw','RGB',0,-1).save(HERE/'预览'/('板色对比-'+name+'.png'))
    with (HERE/'核验'/'板色可见面积.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['板型','视角与简化条件','机身投影像素','主板可见像素','丝印像素','主板与丝印占机身 %']);w.writerows(rows)
if __name__=='__main__':run()
