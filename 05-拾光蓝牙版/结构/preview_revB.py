"""Assembled visual mockup only. GLB output in metres. Run with python -B."""
import sys
sys.dont_write_bytecode=True
from case_revB import *
scene=trimesh.Scene()
mat={}
def attach(part,name,color,met=0,rough=.67):
    assert part.status()==md.Error.NoError and part.volume()>0,name
    mesh=part.to_mesh()
    t=trimesh.Trimesh(mesh.vert_properties[:,:3],mesh.tri_verts)
    # convert PCB coordinates to glTF, Y up, Z facing the typist
    t.apply_transform(np.array([[1,0,0,-45],[0,0,1,0],[0,1,0,-49],[0,0,0,1]],float))
    t.apply_scale(.001)
    if color not in mat:
        mat[color]=trimesh.visual.material.PBRMaterial(name='SG_'+color,baseColorFactor=list(bytes.fromhex(color))+[255],metallicFactor=met,roughnessFactor=rough)
    t.visual=trimesh.visual.TextureVisuals(material=mat[color])
    scene.add_geometry(t,node_name=name,geom_name=name)
def poly(xy,z,h):
    a=np.array(xy,float)
    if np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1))<0:a=a[::-1]
    return md.CrossSection([np.ascontiguousarray(a)]).extrude(h).translate((0,0,z))
def stroke(points,z,rad=.37):
    p=M()
    for (x,y),(u,v) in zip(points,points[1:]):
        p+=M.batch_hull([post(x,y,rad,z,z+.13),post(u,v,rad,z,z+.13)])
    return p
green='19483D';ivory='FFF1CC';gold='DBAB75';pink='F38879';black='172F28'
base,plate,lid,_=build()
attach(base,'A Tray with 2 strap slots','337665')
attach(plate,'B Light diffuser','98CEB4')
attach(lid,'C Cover',green)
attach(bores(box(0,0,90,98,-1.6,0),FIX+LID),'PCB size reference','227853')
for n,(x,y) in enumerate(FIX+LID):
    z=PLATE_T if n<4 else SEAT
    screw=post(x,y,2,z,z+1.5)+post(x,y,1,z-(16 if n<4 else 20),z+.2)
    screw-=box(x-1.6,y-.26,x+1.6,y+.26,z+1.1,z+2)
    attach(screw,'Screw '+str(n+1),gold if n<4 else 'DED8C5',.55,.28)
    attach(M.cylinder(1.6,2.2,quality=6).translate((x,y,-9.6)),'Nut '+str(n+1),'A79A78',.5,.32)
for x in (10,80):
    for y in (6.5,91):attach(post(x,y,3.5,-12,-8),f'Foot {x} {y}',black)
attach(rr(-.45,5.7,7.2,14.7,1,4.15,7.15),'USB C','979993',.7,.3)
attach(box(-.52,6.7,-.45,13.7,4.7,6.6),'USB slot',black)
attach(box(0,1.2,23.5,19.2,2.54,4.14),'Controller size reference',black)
for n,x in enumerate(X):
    y=Y[0]
    attach(box(x-6,y-6,x+6,y+6,0,7.1),f'EC11 {n+1}','A29E8E',.5,.3)
    attach(post(x,y,6.8,7.1,9.3),f'Ring {n+1}',black)
    knob=post(x,y,7.5,9,19.8)+M.cylinder(.75,7.5,6.85,quality=64).translate((x,y,19.8))
    attach(knob,f'Knob {n+1}',ivory)
    a=np.deg2rad([-35,27,-20,51][n]-90)
    attach(stroke([(x+np.cos(a)*v,y+np.sin(a)*v) for v in [3.2,6.15]],20.55,.42),f'Index {n+1}',pink)
    attach(post(x,LEDY,1,.05,1.1),f'Encoder LED {n+1}',pink)
for n,(x,y) in enumerate(((x,y) for y in Y[1:] for x in X)):
    attach(rr(x-6.65,y-6.65,x+6.65,y+6.65,.9,0,8.5),f'MX {n+1}','4A7D6A')
    key=M.batch_hull([rr(x-9,y-9,x+9,y+9,1.4,6.9,9.35),rr(x-7.2,y-7.2,x+7.2,y+7.2,1.7,15,15.45),rr(x-6.55,y-6.55,x+6.55,y+6.55,1.7,15.6,15.9)])
    attach(key,f'Key {n+1}',ivory if n<8 else ('AEDDC3' if n<11 else pink))
    if n==11:
        a=np.linspace(0,2*np.pi,90,endpoint=False)
        heart=poly([(x+3.8*np.sin(t)**3,y-.3-.235*(13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t))) for t in a],15.9,.13)
        attach(heart,'Heart transfer',ivory)
    if n in (8,9,10):
        sign=-1 if n==8 else 1
        symbol=poly([(x+sign*a,y+b) for a,b in [(-2.4,-3),(2.5,0),(-2.4,3)]],15.9,.13)
        if n!=9:symbol+=stroke([(x+3.2*sign,y-2.5),(x+3.2*sign,y+2.5)],15.9,.39)
        attach(symbol,f'Media transfer {n}',green)
# Optional decal artwork on the lid. All production STLs are blank.
attach(post(62,8.6,4.75,11.8,11.91),'Sun graphic',pink)
hill=poly([(43,14.1),(49,11.6),(55,10.2),(61,10.8),(68,12.7),(73,12.4),(79,11.1),(79,16.5),(43,16.5)],11.92,.05)
attach(hill,'Hills graphic','8BC0A3')
attach(stroke([(43,15.65),(50,15.10),(57,14.85),(65,13.65),(72,11.05),(79,9.9)],11.98,.17),'Horizon graphic',ivory)
for x,y in [(49,6.3),(73,5.85),(77,7.3)]:
    attach(poly([(x,y-1.1),(x+.26,y-.26),(x+1,y),(x+.26,y+.26),(x,y+1.1),(x-.26,y+.26),(x-1,y),(x-.26,y-.26)],11.8,.14),f'Star {x}',ivory)
out=OUT/'拾光B-装配外观.glb'
scene.export(out)
r=trimesh.load(out,force='scene')
assert len(r.geometry)==len(scene.geometry) and all(len(g.faces) for g in r.geometry.values())
print('GLB',len(r.geometry),'parts',np.round(r.extents*1000,3),'mm')
assert np.allclose(r.extents*1000,[95,32.68,116],atol=.02)


