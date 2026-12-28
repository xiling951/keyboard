"""独立复算拾光 L 正式导出和采购表。仅用 Python 3.9+ 标准库，默认只读。"""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
BUY = ROOT / '采购'
# 按 B01～B36 的顺序独立锁定当前采购料号与一台整机数量，含三脚轴体。
SKUS = """C81720 C5187524 C2934560 C54973763 C2861545 C51118 C7484 C7519 C5280578
C165948 C6332181 C370970 C49352235 C49234237 C52917434 C2128 C25804 C23186
C25808 C25819 C22918 C374388 C22369801 C14663 C89188 C1705 C880609 C98192
C105526 C84455 C22940 C217079 C103434 C164913 C163919 C7835""".split()
NEEDS = [1,1,1,2,1,1,1,3,1,2,1,4,12,12,24,16,9,2,1,3,1,1,2,17,5,1,8,1,1,4,8,4,2,2,1,1]
FILES = {}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def source(path):
    data = path.read_bytes()
    key = path.relative_to(ROOT).as_posix()
    FILES[key] = hashlib.sha256(data).hexdigest()
    return data.decode('utf-16' if path.suffix == '.tsv' else 'utf-8-sig')


def table(path):
    return list(csv.DictReader(io.StringIO(source(path)), delimiter='\t' if path.suffix == '.tsv' else ','))


def unique(rows, key, label):
    out = {}
    for r in rows:
        k = key(r) if callable(key) else r[key]
        check(k and k not in out, f'{label} 空编号或重复 {k!r}')
        out[k] = r
    return out


def splitrefs(s):
    return [r.strip() for r in s.split(',') if r.strip()]


def buying():
    specs = unique(table(BUY/'36项选型复核.csv'), '编号', '选型')
    evidence = unique(table(BUY/'商城价格证据.csv'), '商品编号', '证据')
    allrows = table(BUY/'采购清单.csv')
    check(len(specs) == len(evidence) == len(SKUS) == len(NEEDS) == 36 and sum(NEEDS)==157, '选型总数变化')
    check({r['方案'] for r in allrows} == {'C', 'S'}, '方案名发生变化')
    sets = {}
    lc = unique(table(BUY/'合单立创29项.csv'), '商品编号', '立创')
    sh = unique(table(BUY/'合单圣禾堂7项.csv'), '立创编号', '圣禾堂')
    net = unique(table(BUY/'电子料配单.csv'), '商品编号', '净需')
    whole = unique(table(BUY/'商城整组配单.csv'), '商品编号', '整组')
    check(len(lc)==29 and len(sh)==7 and not lc.keys() & sh.keys() and lc.keys() | sh.keys()==set(SKUS), '合单覆盖异常')
    check(set(net)==set(whole)==set(SKUS), '电子料配单覆盖异常')
    for v in 'CS':
        rows = unique((r for r in allrows if r['方案']==v and r['编号'].startswith('B')), '编号', v)
        small = unique((r for r in table(BUY/('C小批省钱询价.csv' if v=='C' else 'S无券小批询价.csv'))
                        if r['编号'].startswith('B')), '编号', '无券小批')
        check(rows.keys()==specs.keys()==small.keys(), f'{v} 电子料编号不全')
        on, off = {}, {}
        for i, (sku, n) in enumerate(zip(SKUS, NEEDS), 1):
            code = f'B{i:02d}'
            r, s, e, m = rows[code], specs[code], evidence[sku], small[code]
            tag = v+' '+code
            check(sku==s['商品编号']==r['立创编号']==m['立创编号'], tag+' SKU')
            check(e['料名']==s['订货料号']==r['料号或规格']==m['料号或规格'], tag+' 订货型号')
            check(s['设计封装']==r['封装']==m['封装'], tag+' 封装')
            check(n==int(s['每台净需'])==int(e['单台净用'])==int(r['单台用量'])==int(m['单台用量'])
                  ==int(net[sku]['采购数量']), tag+' 净用量')
            check(int(whole[sku]['采购数量'])==int(r['计划购买量'])>=n, tag+' 整组不足')
            check(int(m['降本询购量'])==int(r['降本询购量'])>=n, tag+' 小批不足')
            order = lc[sku]['采购数量'] if sku in lc else sh[sku]['合单购买量']
            check(int(order)==int(r['合单购买量'])>=n, tag+' 合单不足')
            if sku in sh:
                check(sh[sku]['编号']==code and sh[sku]['料号或规格']==r['料号或规格'], tag+' 圣禾堂型号')
            refs = splitrefs(r['板上位号'])
            wires = splitrefs(r['板外手焊'])
            check(refs==splitrefs(s[v+'板上位号']) and wires==(splitrefs(s['S板外位号']) if v=='S' else []), tag+' 位号')
            check(len(refs)+len(wires)==(0 if code=='B14' else n), tag+' 位号与净需不符')
            for where, items in [(on,refs),(off,wires)]:
                for ref in items:
                    check(ref not in on and ref not in off, tag+' 重复位号 '+ref)
                    where[ref] = s
        check(set(off)==({'K1','K5','K9','L1','L5','L9'} if v=='S' else set()), v+' 手焊集合')
        sets[v] = on
        print(f'{v} 采购 36 项，板上 {len(on)}，板外手焊 {len(off)}，另购轴体 12，共 {len(on)+len(off)+12} 件。')
    print('净量、整组数量、无券小批数量、立创 29 项与圣禾堂 7 项合单数量相符。')
    return sets


def verify_pins(v, pins):
    """以引脚号核对关键器件，短横线表示设计悬空。"""
    def seq(ref, nets, start=1):
        for j, name in enumerate(nets.split(),start):
            want = '' if name=='-' else name
            check(pins[(ref,str(j))]==want, f'{v} {ref}.{j} 期望 {want}')
    seq('U1','V33 - - - - - NRST GND V33 ROW0 ROW1 ROW2 ROW3 - - - PIX - E1A E1B E2A E2B GND V33')
    seq('U1','E3A E3B E4A E4B - BLE_RX BLE_TX HKM HKP SWDIO GND V33 SWCLK - - COL0 COL1 COL2 COL3 BOOT ENC_12 ENC_34 GND V33',25)
    seq('U2','GND XO XI HCM HCP HAM HAP HDM HDP HKM HKP GND H33 - HUM HUP - - GND V5 H33 - - - PON_N OC_N - GND')
    seq('U3','V33 C3_EN BLE_RX BLE_TX - - C3_IO8 C3_BOOT GND - C3_RX0 C3_TX0 C3_DM C3_DP - C3_IO2 - - GND')
    seq('U4','V5 GND SYS_FAULT SYS_EN SYS_LIM VBUS')
    seq('U5','PORT5 GND RAW_OC_N PON_N EXT_LIM V5')
    seq('U6','PORT5 PORT5 GND PORT5 RAW_OC_N - - IREF CCC1 GND CCC2 TYPE5 GND')
    seq('U7','V5 GND V5 - V33')
    seq('U8','GND PIX GND PX5 V5')
    seq('U9','- OC_RC GND OC_N H33')
    seq('Y1','XI GND XO GND')
    seq('Q1','START GND SYS_EN')
    seq('Q2','RAW_OC_N GND OC_DIS')
    seq('TVS1','HUP GND HUM HUM VBUS HUP')
    seq('TVS2','HCM GND HCP HCP TYPE5 HCM')
    seq('TVS3','HAM GND HAP HAP PORT5 HAM')
    seq('J3','PORT5 HAM HAP GND')
    seq('TP4','GND C3_RX0 C3_TX0 C3_EN C3_BOOT V33')
    for ref, rail, cc, usb in [('J1','VBUS','CCU','HU'),('J2','TYPE5','CCC','HC')]:
        for pin, net in [('A1B12','GND'),('A12B1','GND'),('A4B9',rail),('A9B4',rail),
                         ('A5',cc+'1'),('B5',cc+'2'),('A6',usb+'P'),('B6',usb+'P'),
                         ('A7',usb+'M'),('B7',usb+'M'),('A8',''),('B8','')]:
            check(pins[ref,pin]==net,ref+'.'+pin)
    for ref, net in [('C16','VBUS'),('C19','PORT5'),('C20','PORT5'),('C22','TYPE5'),
                     ('C32','PORT5'),('C33','PORT5'),('C36','V33'),('C37','V33'),
                     ('R11','SYS_LIM'),('R13','EXT_LIM'),('R14','IREF')]:
        seq(ref, net+' GND')
    seq('R29','HDM C3_DM')
    seq('R30','HDP C3_DP')
    if v=='S':
        seq('J5','SW1 SW5 SW9 COL0')
        seq('J6','GND V5 DI9 DI13')
    for index in range(4):
        ref = f'E{index+1}'
        for pin,net in [('A',ref+'A'),('B',ref+'B'),('C','GND'),('D',f'COL{index}'),
                        ('E',f'SW{index+13}'),('MP1','GND'),('MP2','GND')]:
            check(pins[ref,pin]==net,ref+'.'+pin)
        bias = 'ENC_12' if index<2 else 'ENC_34'
        seq(f'R{17+index*2}',bias+' '+ref+'A')
        seq(f'R{18+index*2}',bias+' '+ref+'B')
        seq(f'R{25+index}',f'COL{index} V33')
    for i in range(1,17):
        seq('D'+str(i), f'ROW{(i-1)//4} SW{i}')
        if i<=12 and (v=='C' or i not in (1,5,9)):
            seq('K'+str(i),f'COL{(i-1)%4} SW{i}')
    order = [4,3,2,6,7,8,12,11,10,9,5,1]+list(range(13,25))
    for i,j in zip(order,order[1:]+[None]):
        if v=='S' and i in (1,5,9):
            continue
        out = 'PIX_EXT' if j is None else f'DI{j}'
        seq(f'L{i}',f'{out} GND DI{i} V5')


def board(v, parts, job):
    folder = ROOT/'电路'/v
    names = unique(table(folder/'位号.csv'), '位号', v+' 位号')
    data = json.loads(source(folder/'placement.json'))
    check(set(names)==set(data['parts']), v+' 设计位号')
    check(set(job)==set(parts), v+' 工序表覆盖')
    padlist = defaultdict(list)
    pins = {}
    keys = Counter()
    for p in data['pads']:
        if not p['plated'] or not p['pin']:
            continue
        ref = p['ref']
        key = ref,p['pin']
        check(pins.setdefault(key,p['net'])==p['net'],f'{key} 多盘网络冲突')
        padlist[ref].append(p)
        if p['net']:
            keys[ref,p['pin'],p['net'],p['x'],p['y'],['T','B','TB'][p['z']]]+=1
    wire = Counter((r['位号'],r['引脚'],r['网络'],float(r['X']),float(r['Y']),r['层'])
                   for r in table(folder/'网表.csv'))
    check(wire==keys, v+' 网表脚位坐标和面别 '+str(list((keys-wire).keys())[:3]))
    verify_pins(v,pins)
    check(len(padlist['U3'])==27 and sum(p['pin']=='19' for p in padlist['U3'])==9, v+' 模组底焊盘')
    for ref,s in parts.items():
        j = job[ref]
        pads = padlist[ref]
        pth = sum(bool(p['drill']) for p in pads)
        check((j['采购编号'],j['物料'],j['封装'])==(s['编号'],s['订货料号'],s['设计封装']), ref+' 工序料号')
        check(j['安装面']==('正面' if names[ref]['面']=='正' else '反面'),ref+' 工序面别')
        check(int(j['贴片焊盘数'])==len(pads)-pth and int(j['镀通孔数'])==pth,ref+' 工序焊盘数')
    center = lambda p:(p['x'],p['y'])
    distances = []
    for cap in ('C19','C20','C21','C32','C33'):
        distance = min(math.dist(center(a),center(b)) for a in padlist['U6'] if a['pin'] in ('1','2')
                       for b in padlist[cap] if b['net']=='PORT5')
        distances.append(f'{cap} {distance:.3f}')
    print(f'{v} 到 U6 输入焊盘的最近中心直线距离（mm）  '+', '.join(distances))
    for version in ['R5','G4']:
        name = ('SG12L-' if v=='C' else 'SG12L-S-')+'project'+version
        folder = ROOT/'核验'/v/'native'/name/'reopen'/'export'
        bom = table(folder/'BOM.tsv')
        pick = unique(table(folder/'Placement.tsv'),'Designator',name+' 贴装')
        net = unique(json.loads(source(folder/'Netlist.net'))['components'].values(),
                     lambda c:c['props']['Designator'],name+' 原生网表')
        check(set(pick)==set(net)==set(names), name+' 位号全集')
        selected = set()
        for r in bom:
            items = splitrefs(r['Designator'])
            check(len(items)==int(r['Quantity']) and items, name+' BOM 数量')
            for ref in items:
                check(ref in parts and ref not in selected, name+' 重复或多列 '+ref)
                selected.add(ref)
                check((r['Value'],r['Footprint'])==(parts[ref]['设计值'],parts[ref]['设计封装']),name+' BOM 值或封装 '+ref)
        check(len(bom)==35 and selected==parts.keys(), name+' BOM 组数或覆盖')
        actual = {}
        for ref,c in net.items():
            p,n,t = c['props'],names[ref],pick[ref]
            tag = name+' '+ref
            check(p['Add into BOM']==('yes' if ref in selected else 'no'),tag+' 是否采购')
            check(t['Footprint']==n['封装']==p['FootprintName']==p['Supplier Footprint'],tag+' 封装')
            check(t['Device']==p['Value']==n['品名'],tag+' 品名')
            front = n['面']=='正'
            check(t['Layer']==('T' if front else 'B') and p['PCB Layer']==('TopLayer' if front else 'BottomLayer'),tag+' 面别')
            check(int(t['Pins'])==len(padlist[ref]),tag+' 焊盘数量')
            xx,yy = float(t['Ref X'].removesuffix('mm')),-float(t['Ref Y'].removesuffix('mm'))
            check(math.dist((xx,yy),(float(n['X']),float(n['Y'])))<0.0001, tag+' 参考点坐标')
            check(float(t['Rotation'])%360==((0 if front else 180)-float(n['顺时针']))%360,tag+' 角度')
            for number, info in c.get('pinInfoMap',{}).items():
                actual[ref,number] = info['net']
        check(actual==pins, name+' 引脚网络 '+str(sorted(set(actual.items())^set(pins.items()))[:4]))
        count = sum(bool(n) for n in actual.values())
        check(count==(507 if v=='C' else 497),name+' 有名引脚数')
        print(f'{name}  {len(bom)} 组，装板 {len(selected)}，位号 {len(net)}，逻辑脚 {len(actual)}，'
              f'有名 {count}，悬空 {len(actual)-count}，非空网络 {len(set(actual.values())-{""})}，'
              f'有名实体焊盘 {sum(keys.values())}，通过。')


def main():
    orders = buying()
    jobs = table(BUY/'焊接询价工序.csv')
    for v in 'CS':
        board(v, orders[v], unique((r for r in jobs if r['板型']==v),'位号','工序表'))
    print('通过文件一致性与关键脚网静态核对。未审核实时商品、焊接结果或实物供电。')
    print('\n本次输入文件 SHA-256，路径相对 06 目录')
    for path, digest in sorted(FILES.items()):
        print(digest+'  '+path)


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError, csv.Error) as exc:
        sys.exit('核对失败 '+str(exc))
