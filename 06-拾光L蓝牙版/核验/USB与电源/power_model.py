"""Analytical sensitivity examples for C5. Not a compliance test, not measured currents."""
from pathlib import Path
import csv,math,json,re
from collections import Counter
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
def uf(value):
    raw=value.split('/')[0]
    m=re.fullmatch(r'(\d+)([nu])(\d*)',raw);assert m,value
    return float(m[1]+'.'+m[3])*(.001 if m[2]=='n' else 1)
caps={}
for v in 'CS':
    raw=json.loads((ROOT/'电路'/v/'layout.json').read_text('utf8'))
    cap=Counter()
    for p in raw['pads']:
        if p['ref'].startswith('C') and p['net'] in ('VBUS','V5','V33','H33','PORT5','TYPE5'):
            cap[p['net']]+=uf(raw['parts'][p['ref']]['value'])
    caps[v]={n:round(a,3)for n,a in cap.items()}
    assert caps[v]==dict(VBUS=10.,V5=30.8,V33=46.3,H33=2.1,PORT5=400.1,TYPE5=4.7),caps
cap=caps['C']
limit=500.
ext=60000/249
u1=27.2+.345+8*3.6/(2.4*.99)+4*3.6/(3.3*.99)
budget=10. # A deliberate sensitivity allowance, not a measured auxiliary total
lines=[f"{n} = {total:.1f} µF"for n,total in sorted(cap.items())]
charge=cap['V5']*5+(cap['V33']+cap['H33'])*3.3
lines.append(f"按线性稳压器净输出电荷折算，U4 后且 U5 前约 {charge:.2f} µC。理想 500 mA 为 {charge/limit:.3f} ms。")
lines.append(f"U5 输出 PORT5 约 {cap['PORT5']*5:.1f} µC。理想 {ext:.2f} mA 为 {cap['PORT5']*5/ext:.3f} ms。")
def time_to(volts,release,load):
    initial=release*ext
    if load>=initial:return float('inf')
    return cap['PORT5']*volts/((1-release)*ext)*math.log((ext-load)/(initial-load))
for alpha in [.40,.54,.65]:
    for pre in [0,50,80,100,130]:
        t=time_to(5,alpha,pre)
        elapsed='此假设下无法起升' if math.isinf(t) else f'{t:.2f} ms'
        lines.append(f"U5 线性折返算例，起始 {alpha:.0%}，预接恒流 {pre:3d} mA，{elapsed}")
rows=[['模式','U1组/mA','U2参考/mA','全白平均/mA','U3假设/mA','其他预留/mA','下游合计/mA','总计/mA','距500mA/mA','距425mA/mA']]
for mode,n,chip in [('有线且C3深睡',6,[.005]),('USB与蓝牙',4,[80,150,262]),('未枚举外供',10,[80,150,262])]:
    rgb=24*36*n/255
    for hub in [21,85]:
        for ble in chip:
            for load in ([0] if n==10 else [0,100,200]):
                total=u1+hub+rgb+ble+budget+load
                rows.append([mode,*[round(a,3) for a in (u1,hub,rgb,ble,budget,load,total,500-total,425-total)]])
for v in 'CS':
    with (OUT/v/'V5主干.csv').open('r',encoding='utf-8-sig') as file:
        r={row[0]:float(row[6])for row in list(csv.reader(file))[1:]}
    # A specified-current tree. No return path, barrel, regulator or connector drop included.
    refs=['U2.20','U5.6','U7.1']
    loads=[.085,.200,.175]
    allr=r['共干 全部'];dual=r['共干 U2/U5']
    common=allr*sum(loads);two=(dual-allr)*sum(loads[:2])
    lines.append(f"{v}，V5 三路 85、200、175 mA，公共段压降 {common:.3f} mV，再共用的 U2/U5 段压降 {two:.3f} mV。")
    for j,name in enumerate(refs):
        drop=common+(two if j<2 else 0)+loads[j]*(r[name]-(dual if j<2 else allr))
        lines.append(f"{v}，U4.1 至 {name} 仅正极铜线合计压降 {drop:.3f} mV。")
with (OUT/'电流敏感性.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
(OUT/'上电与供电算例.txt').write_text('\n'.join(lines)+'\n','utf8')
print('PASS C/S rail capacitors, 15 start-up and',len(rows)-1,'current cases, shared V5 path drop.')
