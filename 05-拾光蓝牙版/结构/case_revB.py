"""SG12 Rev B enclosure. Units mm. PCB front view: +x right, +y down, z=0 top copper.
Run with Python 3.11, manifold3d 4, numpy 2, trimesh 5. Outputs to this directory.
"""
from pathlib import Path
import sys
OUT = Path(__file__).resolve().parent
deps = OUT.parents[1] / "_work" / "deps"
if deps.is_dir():
    sys.path.insert(0, str(deps))
import numpy as np
import manifold3d as md
import trimesh

M = md.Manifold
W,H=90.0,98.0
X=[round(16.425+19.05*i,3) for i in range(4)]
Y=[30.0,49.75,68.80,87.85]
FIX=[(3.5,24.5),(86.5,24.5),(3.5,94.0),(86.5,94.0)]
LID=[(35,4),(85,14)]
FOOT=(34.5,17.5)
LEDY=39.60
EAR=[45,75]
HUBS=[('UNITEK H1340CGY01',109.8,35.5,13.5),('ORICO XHJ2U2C-G2',56.9,56.9,20.7)]
# z levels and hardware
BASEZ,INSIDE,PCBBOT,PCB,TOP=-8.0,-6.0,-1.6,0.0,4.8
PLATE_B,PLATE_T=3.5,5.0
CAP_B,CAP_T,SEAT=10.0,11.8,9.5
SEAT_D,BORE=5.4,2.4
PLATE_START=20.2
USB_Y=(1.45,18.95)
log=[]
def box(x0,y0,x1,y1,z0,z1):
    return M.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def post(x,y,r,z0,z1):
    return M.cylinder(z1-z0,r,quality=64).translate((x,y,z0))
def rr(x0,y0,x1,y1,r,z0,z1):
    assert min(x1-x0,y1-y0)>=2*r
    xy=np.array([[x+np.cos(a)*r,y+np.sin(a)*r,z]
        for x in (x0+r,x1-r) for y in (y0+r,y1-r)
        for a in np.arange(64)*np.pi/32 for z in (z0,z1)])
    return M.hull_points(xy)
def bores(part,pts):
    for x,y in pts: part-=post(x,y,BORE/2,-13,15)
    return part
def build():
    # Tray and bosses. Each rear upright contains a vertical slot and a lower shelf.
    base=rr(-2.5,-2.5,W+2.5,H+2.5,4.2,BASEZ,TOP)-rr(-.5,-.5,W+.5,H+.5,.75,INSIDE,7)
    base-=box(-4,USB_Y[0],1,USB_Y[1],-.4,7)
    for x,y in FIX+LID: base+=post(x,y,2.9,INSIDE-.1,PCBBOT)
    base=bores(base,FIX+LID)
    for x in EAR:
        tab=rr(x-8.2,-11.5,x+8.2,-1.25,1.25,BASEZ,TOP)
        tab+=rr(x-8.2,-15.5,x+8.2,-9.4,1.25,BASEZ,-6.2)
        tab-=rr(x-5.7,-8.7,x+5.7,-5.3,.6,-9,6)
        base+=tab
    # 14.1 MX apertures. LED windows open into the EC11 apertures.
    plate=rr(0,PLATE_START,W,H,2.65,PLATE_B,PLATE_T)
    for x in X:
        plate-=box(x-7.4,Y[0]-8.55,x+7.4,Y[0]+8.55,2,6)
        plate-=box(x-1.55,38.2,x+1.55,41.15,2,6)
        for y in Y[1:]:
            plate-=box(x-7.05,y-7.05,x+7.05,y+7.05,2,6)
    for x,y in FIX: plate+=post(x,y,2.90,0,PLATE_B+.1)
    plate=bores(plate,FIX)
    # Top lid, screw seats are recessed to keep common 20 mm screws.
    lid=rr(-2,-2,W+2,20.8,2.8,CAP_B,CAP_T)
    for x,y in LID:
        lid+=post(x,y,2.9,0,CAP_B+.1)
        lid+=post(x,y,3.7,7.80,CAP_B+.1)
        lid-=post(x,y,SEAT_D/2,SEAT,13)
    lid+=post(*FOOT,2.1,0,CAP_B+.1)
    # Back and front stiffening ribs keep the module end cantilevered.
    lid+=box(1,-2,W-1,-.45,5.25,CAP_B+.1)
    lid+=box(1,19.7,W-1,20.8,5.5,CAP_B+.1)
    lid+=box(W+.2,1,W+2,17.8,5.25,CAP_B+.1)
    lid=bores(lid,LID)
    test=rr(0,0,54,25,2,0,1.5)
    test-=box(3,5.45,17.1,19.55,-1,3)
    test-=box(21,3,35.8,20.10,-1,3)
    test-=box(26.85,19.9,29.95,22.7,-1,3)
    test-=post(45,6.5,BORE/2,-1,3)
    test-=rr(39.3,15.8,50.7,19.2,.6,-1,3)
    return base,plate,lid,test

def write_mesh(part,stem,flip=False):
    assert part.status()==md.Error.NoError,stem
    mesh=part.to_mesh()
    t=trimesh.Trimesh(mesh.vert_properties[:,:3],mesh.tri_verts)
    # Assembly coordinates use +Y towards the user. Flip for the right-handed STL,
    # then rotate the plates 180 degrees about X for face-down printing.
    t.apply_scale([1,-1,1])
    if flip:t.apply_scale([1,-1,-1])
    t.apply_translation(-t.bounds[0])
    p=OUT/(stem+'.stl')
    t.export(p)
    r=trimesh.load(p)
    assert r.is_volume and r.is_watertight and r.is_winding_consistent and r.body_count==1,stem
    assert len(r.split(only_watertight=False))==1
    assert abs(r.volume-part.volume())<.03
    s=' × '.join(f'{v:.2f}' for v in r.extents)
    log.append(f'{stem}.stl   {s} mm　{r.volume/1000:.3f} cm³　{len(r.faces)} 个三角面　单体、封闭、法向一致')
    return r.volume
def validate(base,plate,lid):
    checks=[]
    def clear(name,one,two):
        overlap=(one^two).volume()
        assert abs(overlap)<1e-5,(name,overlap)
        checks.append((name,overlap))
    casing=base+plate+lid
    board=bores(box(0,0,W,H,PCBBOT,PCB),FIX+LID)
    for name,part in [('底盒',base),('定位板',plate),('顶盖',lid)]:
        clear(name+'与裸板',part,board)
    clear('底盒与定位板',base,plate)
    clear('底盒与顶盖',base,lid)
    clear('定位板与顶盖',plate,lid)
    clear('主控、按钮及排针 23.5 × 18 × 9.0 包络',casing,box(0,1.2,23.5,19.2,0,9))
    clear('USB-C 插头 14.5 × 7.5，中心 Y10.2 Z5.6',casing,box(-19,2.95,0,17.45,1.85,9.35))
    clear('天线保留区域上方 9 × 11 × 9.5',casing,box(21,5,30,16,0,9.5))
    for j,(x,y) in enumerate(FIX+LID):
        z=PLATE_T if j<4 else SEAT
        screw=post(x,y,1,z-(16 if j<4 else 20),z)+post(x,y,2.1,z,z+1.6)
        nut=post(x,y,2.35,BASEZ-1.6,BASEZ)
        clear(f'M2 位置 {j+1}',casing+board,screw+nut)
        assert z-(16 if j<4 else 20)>BASEZ-4
    for x in X:
        clear('旋钮帽 Ø15 @ '+str(x),casing,post(x,Y[0],7.5,7,22))
        clear('EC11 14 × 16.4 @ '+str(x),casing,box(x-7,21.8,x+7,38.2,0,7))
        clear('旋钮灯 2.0 × 2.0 直射光路 @ '+str(x),casing,box(x-1,LEDY-1,x+1,LEDY+1,0,9))
        for y in Y[1:]:
            loc=f'({x}, {y})'
            clear('MX 14.0 方形 '+loc,casing,box(x-7,y-7,x+7,y+7,0,5.4))
            clear('键帽 18.4 方形 '+loc,casing,box(x-9.2,y-9.2,x+9.2,y+9.2,5.6,19))
            clear('正面 LED 中心下偏 5.08 '+loc,casing,box(x-1,y+4.08,x+1,y+6.08,0,4.9))
    for x in EAR:
        clear(f'穿带口 x={x}，10 × 2',casing,box(x-5,-8,x+5,-6,-11,9))
    # Check the base has no ribs or feet in the light paths. Intended 2 mm
    # translucent floor below INSIDE is not part of the free-air clearance.
    for x,y in ((3.9,43),(86.1,43),(86.1,76),(3.9,76)):
        clear(f'底灯至内底 ({x},{y})',base,box(x-1,y-1,x+1,y+1,INSIDE,PCBBOT))
    for x in (10,80):
        for y in (6.5,91):
            clear(f'脚垫定位 ({x},{y})',casing,post(x,y,3.5,-12,BASEZ))
            assert min(np.hypot(x-a,y-b) for a,b in FIX+LID)>3.5+2.35
    clear('PCB 天线保留区上方',casing,box(19,4.3,30.5,15.8,0,9.5))
    # SMD component body envelopes on the top plate area, incl. solder lands.
    for name,bounds in [('PCF8574T',(45,4.8,57,15.2)),('AHCT1G125',(35.3,9.4,39.7,12.6)),
                         ('R1/R2',(57.5,3.4,60.5,6.9)),('C21',(53.8,2,56.8,3.3)),
                         ('C22',(36.5,7.4,39.5,8.7)),('R3',(39.5,13.3,42.5,14.7)),
                         ('C23',(3.0,6.1,6.2,7.5)),('R4',(32.25,9.6,33.45,12.4))]:
        clear(name+' 上方与侧向净空',casing,box(*bounds,0,2.5))
    for name,w,h,t in HUBS:
        rear=box(60-w/2,-11.5-h,60+w/2,-11.5,-6.2,t-6.2)
        clear(name+' 外形包络',casing,rear)
        assert min(EAR)-5>60-w/2 and max(EAR)+5<60+w/2
    log.append(f'\n装配坐标系布尔相交抽查 {len(checks)} 组，体积容差 0.00001 mm³。')
    for name,value in checks:log.append(f'通过  {name}　{abs(value):.6f} mm³')
    log.extend(['','采用设计输入及简化长方体/圆柱包络，不代表实物测量。未检查开关内部 LED 避让、焊点、轴座细节、实际 PCB 铜箔、射频性能、USB 接口遮挡、扎带强度、打印变形和装配手感。'])
def main():
    parts=build()
    volume=0
    for idx,(part,stem,flip) in enumerate(zip(parts,['A-底盒','B-定位板含支脚','C-可拆顶盖','T-试孔片'],[False,True,True,False])):
        v=write_mesh(part,stem,flip)
        if idx!=3:volume+=v
    log.append(f'\nA+B+C 实体体积共 {volume/1000:.3f} cm³，不含试孔片、支撑和耗损。')
    validate(*parts[:3])
    (OUT/'网格检查.txt').write_text('\n'.join(log)+'\n',encoding='utf-8-sig')
    print('PASS: 4 STL / {:.3f} cm3 (excl. gauge) / see log'.format(volume/1000))
if __name__=='__main__':main()


