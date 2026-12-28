"""Compare the archived Standard client files to the SG12B source. No EDA changes."""
import hashlib, json, shutil, subprocess, sys, tempfile, zipfile
from collections import Counter
from pathlib import Path
D=Path(__file__).resolve().parent
B=D.parent/'电路'
data=lambda s:json.loads(s.decode('utf-8-sig'))
sha=lambda s:hashlib.sha256(s).hexdigest()
if not __debug__:raise RuntimeError('Assertions required')
with zipfile.ZipFile(B/'SG12B-嘉立创工程.zip') as z:
    assert z.testzip() is None
    pcb=z.read('SG12B-ENIG/NEW_PCB.json')
    sch=z.read('SG12B 拾光蓝牙键盘/SG12B 拾光蓝牙键盘.json')
    for item in ('SG12B-ENIG','SG12B 拾光蓝牙键盘'):
        meta=data(z.read(item+'/info'))
        assert meta['name']==item and len(meta['documents'])==1
def flatten(doc):
    maps={}
    for shape in doc['shape']:
        parts=shape.split('#@$')
        ref=next((a.split('~')[10] for a in parts if a.startswith('TEXT~P~')),'PCB')
        for part in parts:
            f=part.split('~'); typ=f[0]
            if typ=='TEXT':continue
            ix,attrs,nums={
                'LIB':(6,[3,7],[1,2,4]), 'PAD':(12,[1,6,7,8,15],[2,3,4,5,9,10,11,13,14]),
                'VIA':(6,[4],[1,2,3,5]),'TRACK':(5,[2,3],[1,4]),'HOLE':(4,[],[1,2,3])
            }[typ]
            key=typ,f[ix]
            assert key not in maps,key
            maps[key]=(ref,tuple(f[k] for k in attrs),tuple(tuple(map(float,(f[k] or '0').split())) for k in nums))
    return maps
raw=(B/'SG12B.json').read_bytes()
a,b=map(data,(raw,pcb))
assert a['DRCRULE']==b['DRCRULE']
orig,actual=map(flatten,(a,b))
assert orig.keys()==actual.keys(),list(orig.keys()^actual.keys())[:4]
count=Counter(t for t,k in actual)
assert count==Counter(LIB=82,TRACK=1169,VIA=149,HOLE=66,PAD=257),count
worst=0
for k in orig:
    x,y=orig[k],actual[k]
    assert x[:2]==y[:2],(k,x[:2],y[:2])
    for u,v in zip(x[2],y[2]):
        assert len(u)==len(v),(k,u,v)
        diff=max(abs(j-l)*.254 for j,l in zip(u,v))
        assert diff<0.0002,(k,u,v,diff)
        worst=max(worst,diff)
with tempfile.TemporaryDirectory() as name:
    tmp=Path(name)
    for fi in ('extract_schematic.py','SG12B-pad.csv'):shutil.copyfile(B/fi,tmp/fi)
    f=tmp/'SG12B 拾光蓝牙键盘.json';f.write_bytes(sch)
    subprocess.run([sys.executable,'-X','utf8','-B',str(tmp/'extract_schematic.py'),str(f)],check=True)
    result=(tmp/'原理图回读检查.txt').read_text(encoding='utf8').splitlines()
report=f"""SG12B / 嘉立创 EDA 标准版客户端离线存档核对   PASS
工程备份中的 SG12B-ENIG/NEW_PCB.json    SHA256 {sha(pcb)}
设计源 SG12B.json    SHA256 {sha(raw)}
PCB 保存前后按对象 ID 匹配 82 个封装、257 个焊盘、66 个非金属孔、149 个过孔和 1169 条 TRACK（含板框与丝印）。
核对封装及层别、网名、引脚号、孔槽、铜线与坐标。客户端保存涉及数字舍入，单值最大差 {worst:.7f} mm，核对容限 0.0002 mm。DRC 规则相同。
本项不比较文本轮廓和界面偏好。生产层另见原生光绘回读报告。

"""+'\n'.join(result[:8])+"""
无孤立标签、未标网络或悬空电气引脚。已提取客户端存档中的图纸执行上述检查。
本项不包含客户端 ERC、工厂 DFM 和实板测试。两份工程独立保存，不能直接用原理图反向覆盖 PCB。
"""
(D/'客户端存档复核.txt').write_text(report,encoding='utf-8-sig')
print(report[:450])

