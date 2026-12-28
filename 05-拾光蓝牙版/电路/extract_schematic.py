"""Geometric net extraction from EasyEDA Std source, independent of schematic.py."""
import csv,json,hashlib,sys
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
main=Path(sys.argv[1]) if len(sys.argv)>1 else D/'SG12B-SCH.json'
block=json.loads(main.read_text('utf-8-sig'))
if 'schematics' in block:
    assert len(block['schematics'])==1
    sheet=block['schematics'][0]['dataStr']
else:sheet=block
if isinstance(sheet,str):sheet=json.loads(sheet)
if len(sys.argv)==1:assert sheet==json.loads((D/'SG12B-Sheet.json').read_text('utf-8-sig'))
def xy(row):return tuple(float(k) for k in row[:2])
def nat(s):return s[0],int(s[1:])
def prop(name,subs):
    return next(k[12] for k in [s.split('~') for s in subs] if k[0]=='T' and k[1]==name)
expected=Counter()
pkgs={}
for row in csv.DictReader((D/'SG12B-pad.csv').read_text('utf-8-sig').splitlines()):
    if not row['Pin']:continue
    ref=row['Ref'];pkgs[ref]=row['Package']
    expected[ref,row['Pin'],row['Net']]+=1
pins=[];refs={};nc=Counter();segments=[];nets=[];wires=0;attrs={}
for s in sheet['shape']:
    header,*subs=s.split('#@$')
    f=header.split('~')
    if f[0]=='LIB':
        if 'frame_lib' in f[6]:continue
        ref=prop('P',subs)
        assert ref not in refs,ref
        p=f[3].split(chr(96));cfg=dict(zip(p[::2],p[1::2]))
        refs[ref]=cfg['package']
        attrs[ref]=prop('N',subs)
        for elem in subs:
            if not elem.startswith('P~'):continue
            a,b,path,name,number,*tail=elem.split('^^')
            pt=xy(b.split('~'));pid=number.split('~')[4]
            assert xy(a.split('~')[4:6])==pt,(ref,pt)
            assert pid==a.split('~')[3],(ref,pid,a)
            pins.append((ref,pid,pt))
    elif f[0]=='W':
        q=list(map(float,f[1].replace(',',' ').split()))
        assert len(q)%2==0 and len(q)>=4
        points=list(zip(q[::2],q[1::2]));wires+=1
        for a,b in zip(points,points[1:]):
            assert (a[0]==b[0])!=(a[1]==b[1])
            segments.append((a,b))
    elif f[0]=='N':nets.append((xy(f[1:3]),f[5]))
    elif f[0]=='O':nc[xy(f[1:3])]+=1
case_count=sum(refs.get(k)!=v for k,v in pkgs.items())
# The standard client capitalizes SCH package attributes during save.
assert refs.keys()==pkgs.keys() and all(refs[k]==v or refs[k]==v.upper() for k,v in pkgs.items()),[(k,v,refs.get(k)) for k,v in pkgs.items() if v!=refs.get(k)]
assert len(set(z[2] for z in pins))==len(pins)
# All wires on this sheet are orthogonal. Unite every point on a segment, even at its elbow.
points=set(p for s in segments for p in s)|{p for r,k,p in pins}|{p for p,n in nets}|set(nc)
parent={p:p for p in points}
def find(p):
    while parent[p]!=p:
        parent[p]=parent[parent[p]]
        p=parent[p]
    return p
def union(a,b):
    x,y=find(a),find(b)
    if x!=y:parent[y]=x
def on(p,a,b):
    return all(min(a[i],b[i])<=p[i]<=max(a[i],b[i]) for i in (0,1))
inc=Counter()
for j,(a,b) in enumerate(segments):
    for p in points:
        if on(p,a,b):
            union(p,a)
            inc[p]+=1
    for c,d in segments[:j]:
        if (a[0]==b[0]) != (c[0]==d[0]):
            cross=(a[0],c[1]) if a[0]==b[0] else (c[0],a[1])
            if on(cross,a,b) and on(cross,c,d):
                assert cross in [a,b,c,d],('unexpected crossing',cross)
assigned=defaultdict(set)
for p,n in nets:
    assert inc[p],('floating net label',n,p)
    assigned[find(p)].add(n)
assert all(len(ns)==1 for ns in assigned.values()),'multiple labels on one electrical component'
actual=Counter();pins_per_wire=Counter();open_pins=Counter();export=[]
for ref,pid,p in pins:
    if p in nc:
        assert not inc[p] and nc[p]==1,(ref,pid,p)
        open_pins[p]+=1;net=''
    else:
        assert inc[p] and find(p) in assigned,('unlabeled pin',ref,pid,p)
        net=next(iter(assigned[find(p)]));pins_per_wire[find(p)]+=1
    actual[ref,pid,net]+=1
    export.append((ref,pid,net,'NC' if not net else 'NET',int(p[0]),int(p[1]),refs[ref],attrs[ref]))
assert open_pins==nc
assert set(pins_per_wire)=={find(p) for s in segments for p in s}==set(assigned)
assert actual==expected,(actual-expected,expected-actual)
netnames={n for _,_,n in actual if n}
assert len(netnames)==59 and len(pins)==257 and len(nc)==14
# Additional independent polarity and pin map checks.
def verify(ref,k,net):assert actual[ref,str(k),net]==1,(ref,k,net)
for i in range(1,21):
    led='L'+str(i)
    for k,net in enumerate([f'DI{i+1}' if i<20 else '', 'GND', f'DI{i}','V5'],1):verify(led,k,net)
    verify('C'+str(i),1,'GND');verify('C'+str(i),2,'V5')
for i in range(1,17):
    verify('D'+str(i),1,'R'+str((i-1)//4));verify('D'+str(i),2,'SW'+str(i))
    r='E'+str(i) if i<=4 else 'K'+str(i-4)
    verify(r,'S1' if i<=4 else 1,'C'+str((i-1)%4))
    verify(r,'S2' if i<=4 else 2,'SW'+str(i))
    if i<=4:
        for k in 'AB':verify(r,k,r+k)
        verify(r,'C','GND')
with (D/'SG12B-SCH-nets.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f);out.writerow(['Ref','Pin','Net','Status','SCH-X','SCH-Y','Package','Value'])
    out.writerows(sorted(export,key=lambda v:(nat(v[0]),v[1].zfill(3))))
report=[
 'SG12B  /  原理图连接独立回读',
 f'输入 {main.name}    SHA256 {hashlib.sha256(main.read_bytes()).hexdigest()}',
 '从原理图 LIB/P 读取元件与引脚端点，按导线的实际线段、折点、网络标签及未连接标记提取连接。',
 f'元件 {len(refs)}    引脚 {len(pins)}    导线 {wires}    直线段 {len(segments)}    网络标签 {len(nets)}    网络 {len(netnames)}',
 f'接网 {len(pins)-len(nc)}    未接 {len(nc)}（U1 四个、U2 的 INT、L20 的 DO，加 4 只编码器各两个同号 MP 固定端）',
 f'与 SG12B-pad.csv 对照，器件位号、封装、引脚编号、所属网络及重复次数全部相符。封装名仅转大写 {case_count} 项。',
 '不包括没有焊盘编号的 6 个安装孔和 60 个 MX 机械孔。固定端按实际焊盘数保留两个 MP。',
 '通过  16 路按压与隔离二极管的极性、4 个编码器 A/B/C 信号、20 个灯的 DI/DO 链序和各自去耦。',
 '通过  无孤立标签、未标网络、悬空电气引脚、交叉穿线或同一导线异名。详见 SG12B-SCH-nets.csv。',
 '范围限于静态文件。自绘符号未绑定商城库，勿直接反向覆盖既有 PCB。还需 EDA 客户端核图、ERC 与实机验证。']
(D/'原理图回读检查.txt').write_text('\n'.join(report)+'\n',encoding='utf8')
print('\n'.join(report[:5]))
