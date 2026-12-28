"""Parametric STL build. Python 3.11 + manifold3d, trimesh, numpy. Millimetres."""
from dim import *
import numpy as np, trimesh as tm, manifold3d as m
M=m.Manifold
def box(x1,y1,x2,y2,z,h):
    return M.cube((x2-x1,y2-y1,h)).translate((x1,y1,z))
def peg(x,y,r,z,h):
    return M.cylinder(h,r,quality=64).translate((x,y,z))
def rr(x1,y1,x2,y2,r,z,h):
    return M.hull_points(np.array([[x+r*np.cos(a),y+r*np.sin(a),v] for a in np.linspace(0,np.pi*2,64,endpoint=False) for x in [x1+r,x2-r] for y in [y1+r,y2-r] for v in [z,z+h]]))
def cut(part,holes):
    for x,y in holes:part-=peg(x,y,1.2,-10,24)
    return part
def obj(part,name,orientation='base'):
    assert part.status()==m.Error.NoError
    mesh=part.to_mesh()
    t=tm.Trimesh(mesh.vert_properties[:,:3],mesh.tri_verts)
    t.apply_scale([1,-1,1])
    if orientation=='flip':t.apply_scale([1,-1,-1])
    t.apply_translation(-t.bounds[0])
    out=CASE/(name+'.stl')
    t.export(out)
    t=tm.load(out)
    assert t.is_watertight and t.is_volume and t.body_count==1, name
    rec=f"{name}   {t.extents.round(2)} mm   {t.volume/1000:.3f} cm3   {len(t.faces)} faces | watertight | 1 body"
    print(rec)
    records.append(rec)
    return t.volume
records=[]
# PCB top at z=0. PCB bottom -1.6. Four 4.4 mm feet above 2 mm base.
base=rr(-2.5,-2.5,W+2.5,H+2.5,4,-8,12.8)-rr(-.5,-.5,W+.5,H+.5,1.35,-6,12)
# Left USB relief, enlarged to allow moulding on a normal cable.
base-=box(-4,4.5,1,21.5,-.25,9)
for x,y in FIX+LID:base+=peg(x,y,2.95,-6.1,4.5)
base=cut(base,FIX+LID)
# Key plate, top 5 mm over PCB. Integral feet. Use the flat version for cutting.
plate=rr(0,26.55,W,H,2.8,3.5,1.5)
for x in X:
    plate-=box(x-7.4,Y[0]-8.55,x+7.4,Y[0]+8.55,2,6)
    for y in Y[1:]:
        plate-=box(x-7.05,y-7.05,x+7.05,y+7.05,2,6)
plate=cut(plate,FIX)
for x,y in FIX:plate+=peg(x,y,2.9,0,3.6)
plate=cut(plate,FIX)
# Overhanging cover rests on two small feet across the USB end.
cover=rr(0,0,W,25.95,2.3,7.8,1.8)
for x,y in LID:cover+=peg(x,y,3,0,7.95)
for a,b in [(.32,1.88),(24.15,25.7)]:cover+=box(4,a,12,b,0,7.95)
# Drape along far right, leaving the left port unobstructed.
cover+=box(84.5,2.6,86.8,23.2,.25,7.75)
cover=cut(cover,LID)
# test gauge for one key, one shaft module and a screw
test=rr(0,0,47,23,2,0,1.5)-box(4,4.45,18.1,18.55,-1,4)-box(23,2.95,37.8,20.05,-1,4)-peg(42.5,11.5,1.2,-1,4)
total=obj(base,'A-底盒')+obj(plate,'B-定位板含支脚','flip')+obj(cover,'C-可拆顶盖','flip')
obj(test,'T-试孔片')
records.append(f'Total A+B+C = {total/1000:.3f} cm3. Gauge excluded. All lengths mm.')
(CASE/'网格检查.txt').write_text('\n'.join(records),encoding='utf-8-sig')


