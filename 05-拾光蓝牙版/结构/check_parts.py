"""Mechanical envelope check using Rev B PCB data. Run python -B check_parts.py."""
from pathlib import Path
import sys,math,itertools,json
sys.dont_write_bytecode=True
from case_revB import X,Y,W,H,FIX,LID,EAR,FOOT,OUT,PCBBOT,INSIDE
sys.path.insert(0,str(OUT.parent/'设计源文件'))
import board
import shapely as sh
from shapely.geometry import Point,box
from shapely.ops import unary_union
assert (W,H)==(board.W,board.H) and FIX==board.FIX and LID==board.LID and Y==board.Y and all(abs(a-b)<1e-6 for a,b in zip(X,board.X))
foot=board.footprints
pads=board.pins
lines=['拾光 Rev B · 元件与机械净空', '数据取自本版设计源文件 board.py 的封装坐标，单位 mm。']
route=OUT.parent/'电路'/'routing.json'
if route.is_file():
    data=json.loads(route.read_text(encoding='utf-8-sig'))
    assert data['footprints']==json.loads(json.dumps(foot)) and data['pins']==json.loads(json.dumps(pads)), 'routing.json does not match latest footprints'
    lines.append('同版 routing.json 已对比，封装及焊盘记录相符。')
# Check the exported EasyEDA Std shape stream as well as intermediate data.
doc=OUT.parent/'电路'/'SG12B.json'
if doc.is_file():
    raw=json.loads(doc.read_text(encoding='utf-8-sig'))
    sx,sy=raw['head']['x'],raw['head']['y']
    def mm(a,b):return (round((float(a)-sx)*.254,4),round((float(b)-sy)*.254,4))
    drills=[];libs={};outline=[];padloc=[]
    for item in raw['shape']:
        pieces=[v.split('~') for v in item.split('#@$')]
        head=pieces[0]
        if head[0]=='HOLE':drills.append((*mm(head[1],head[2]),round(float(head[3])*.508,4)))
        if head[0]=='TRACK' and head[2]=='10':
            pts=head[4].split();outline.extend(mm(a,b) for a,b in zip(pts[::2],pts[1::2]))
        if head[0]=='LIB':
            ref=next(p[10] for p in pieces if p[0]=='TEXT' and p[1]=='P')
            libs[ref]=(*mm(head[1],head[2]),head[7]=='2')
            for p in pieces:
                if p[0]=='PAD':padloc.append((ref,*mm(p[2],p[3]),p[6]))
                if p[0]=='HOLE':padloc.append((ref,*mm(p[1],p[2]),'hole'))
    assert set(outline)=={(0,0),(0,H),(W,0),(W,H)}
    assert sorted(drills)==sorted((x,y,2.4) for x,y in FIX+LID)
    assert libs=={k:(round(x,4),round(y,4),b) for k,(v,x,y,b) in foot.items() if not k.startswith('H')}
    expect=[(p['ref'],p['x'],p['y'],'hole' if not p['id'] else ('11' if p['drill'] else str(p['layers'][0]+1))) for p in pads if not p['ref'].startswith('H')]
    assert sorted(expect)==sorted(padloc)
    lines.append(f'已直接解析 SG12B.json，板框和 6 个 Ø2.4 安装孔一致，{len(libs)} 个元件中心与装配面、{len(padloc)} 个封装内孔/焊盘位置及层别吻合。')
lines.append(f'板框、6 个固定孔、4 个 EC11、12 个 MX 与 20 个 LED 核对位置。封装 {len(foot)} 组，焊盘 {len(pads)} 条。')
def rect(x,y,w,h):return box(x-w/2,y-h/2,x+w/2,y+h/2)
def pos(ref,x,y,back):
    _,px,py,b=foot[ref];assert abs(x-px)<1e-5 and abs(y-py)<1e-5 and b==back,ref
for i,(x,y) in enumerate(FIX+LID,1):pos('H'+str(i),x,y,False)
for i,x in enumerate(X,1):pos('E'+str(i),x,30,False)
for n,(x,y) in enumerate(((x,y) for y in Y[1:] for x in X),1):
    pos('K'+str(n),x,y,True)
    pos('C'+str(n),x-2.85,y+5.08,True)
for n,(x,y) in enumerate([(x,y+5.08) for y in Y[1:] for x in X]+[(x,39.6) for x in X]+[(3.9,43),(86.1,43),(86.1,76),(3.9,76)],1):
    pos('L'+str(n),x,y,n>16)
pos('U1',11.75,10.2,False)
# Same-side checks. Rectangles include lands. MX sockets use the conservative
# bounding rectangle covering their two staggered contacts and the middle.
parts=[{},{}]; heights={}
def add(side,key,body,z):
    parts[side][key]=body;heights[key]=z
for ref,(value,x,y,back) in foot.items():
    s=int(back); group=ref[0]
    pp=[p for p in pads if p['ref']==ref]
    lands=unary_union([rect(p['x'],p['y'],p['w'],p['h']) for p in pp])
    if group=='H':
        for side in (0,1):add(side,ref,Point(x,y).buffer(2.9,64),0)
    elif group=='K':
        # The MX base must have a cutout over L1..L12. It is checked separately.
        add(1,ref,box(x-8.5,y-7.35,x+7.4,y-.35),3.3)
        add(0,ref+'侧柱',unary_union([Point(x+dx,y).buffer(.875,32) for dx in (-5.08,5.08)]+[Point(x,y).buffer(2,32)]),0)
    elif group=='E':
        add(0,ref,box(x-7,y-8.2,x+7,y+8.2),7)
        add(1,ref+'脚',lands,3.6)
    elif group=='L':add(s,ref,lands.union(rect(x,y,2,2)),1.5)
    elif group=='D':add(s,ref,lands.union(rect(x,y,4.7,2)),1.7)
    elif group in ['C','R']:add(s,ref,lands.envelope,1.6 if '0805' in value else 1.1)
    elif ref=='U1':
        add(1,ref+'脚',lands,3.6)
        add(0,ref+'排针',unary_union([rect(x,yy,22.86,2.54) for yy in (2.58,17.82)]),2.54)
    elif ref=='U2':add(0,ref,lands.union(rect(x,y,7.8,10.6)),2.7)
    elif ref=='U3':add(0,ref,lands.union(rect(x,y,2,3.1)),1.6)
    else:raise ValueError('Update enclosure model for '+ref)
add(0,'顶盖左支脚',Point(*FOOT).buffer(2.1,64),0)
for side,face in enumerate(parts):
    distances=sorted((a.distance(b),na,nb) for (na,a),(nb,b) in itertools.combinations(face.items(),2))
    lines.append(f'\n{"背" if side else "正"}面 {len(face)} 项两两比较，共 {len(distances)} 组。距离较小的 8 组如下。')
    for d,a,b in distances[:8]:lines.append(f'  {a}  ↔  {b}   {d:.3f}')
    assert distances[0][0]>0,distances[:5]
    for name,shape in face.items():
        assert box(0,0,W,H).covers(shape),name
        if side:assert PCBBOT-heights[name]>INSIDE,name
    if not side:
        module=rect(11.75,10.2,23.5,18)
        for key,body in face.items():
            if not key.startswith('U1') and body.intersects(module):
                assert heights[key]<=1.6,key
                lines.append(f'  {key} 位于开发板下。按高度 {heights[key]:.2f}、排针垫高 2.54 计，余量 {2.54-heights[key]:.2f}，还需减去模块背面实际突出量。')
    else:
        rel=[(a.distance(b),na,nb) for na,a in face.items() if na.startswith('K') for nb,b in face.items() if nb.startswith('C')]
        d,na,nb=min(rel)
        lines.append(f'  轴座与背面电容最小间隙 {d:.3f}（{na}、{nb}）。')
        lines.append(f'  轴座按 3.3 高预估，距盒底 {PCBBOT-INSIDE-3.3:.2f}。针脚修至 3.6 以内，距盒底 ≥ {PCBBOT-INSIDE-3.6:.2f}。')
if 'C13' in parts[1]:
    for n in range(13,17):
        ref='C'+str(n);face=parts[1];near=sorted((body.distance(face[ref]),name) for name,body in face.items() if name!=ref)
        lines.append('  '+ref+' 的最近三项　'+'、'.join(f'{name} {d:.3f}' for d,name in near[:3]))
lines.extend(['','此为设计包络，不是来料检验或电路 DRC。下列假设如与实物不符，需更新包络后重测。','轴座相对键中心按 X −8.5…+7.4、Y −7.35…−0.35 外包框，承座高 3.3，底面仅比较同面贴片和引脚。','二极管外形按 4.7 × 2.0，LED 2.0 × 2.0，电容、电阻以两焊盘整体外包框估算。EC11 按 14 × 16.4 估算。','正面仅按轴中心柱和两侧定位柱查碰。键轴底座须能跨过 2020 灯珠及焊点，其开窗和引光结构需实物检查。','未检查搭锡、实际引脚偏斜、阻焊厚度、模块背面零件、屏蔽罩、RF 功能及外接线缆。'])
(OUT/'封装与净空检查.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8-sig')
print('PASS',len(foot),len(pads))


