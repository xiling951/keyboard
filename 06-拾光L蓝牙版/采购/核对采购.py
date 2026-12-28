"""离线核验拾光 L 版采购表。需要 Python 3.9 及以上版本，零第三方依赖。"""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
import argparse,csv,json,re,hashlib
from collections import Counter
here=Path(__file__).resolve().parent
root=here.parent
D=Decimal
def check(cond,text):
    if not cond:
        raise ValueError(text)
def read(path):
    return path.read_text('utf-8-sig')
def sheet(file):
    return list(csv.DictReader(read(file).splitlines()))
def money(amt):
    return D(amt).quantize(D('.01'),rounding=ROUND_HALF_UP)
def indexed(a,col):
    check(len(a)==len(set(r[col] for r in a)),f'{col} 有重复')
    return {r[col]:r for r in a}
def valid_ref(k):
    return not re.fullmatch(r'H\d+|TP\d+|J[456]',k)
def main(file=None):
    offers=sheet(here/'商城价格证据.csv')
    bom=indexed(offers,'商品编号')
    specs=indexed(sheet(here/'36项选型复核.csv'),'编号')
    check(len(specs)==36,'独立规格复核未覆盖 36 组料号')
    shopping=indexed(sheet(here/'商城整组配单.csv'),'商品编号')
    net=indexed(sheet(here/'电子料配单.csv'),'商品编号')
    rows=sheet(here/'采购清单.csv')
    raw=read(here/'采购清单.html')
    table=json.loads(raw.split('<script id="matrix" type="application/json">')[1].split('</script>')[0])
    check(rows==table,'网页数据与 CSV 不一致')
    check(set(bom)==set(shopping)==set(net) and len(bom)==36,'商城料号表不一致')
    print('SG12L  两种方案的采购数量、金额与本地设计数据回读')
    for v in 'CS':
        path=root/'电路'/v/'placement.json'
        pcb=json.loads(read(path)); objects=pcb['parts']
        want={k for k in objects if valid_ref(k)}
        absent={'K1','K5','K9','L1','L5','L9'} if v=='S' else set()
        these=indexed([r for r in rows if r['方案']==v],'编号')
        allpb=[];alloff=[];skus=[];fee=0; target=0; work=0
        for rid,r in these.items():
            minimum,qty=map(int,(r['单台用量'],r['计划购买量']))
            check(qty>=minimum>0 and qty-minimum==int(r['余量']),rid+' 数量错误')
            cash=money(qty*D(r['预算单价元']))
            check(cash>=0 and cash==D(r['预算整行元']),rid+' 价格错误')
            fee+=cash
            low=money(int(r['降本询购量'])*D(r['降本目标单价元']))
            check(int(r['降本询购量'])>=minimum and low==D(r['降本目标整行元']),rid+' 降本目标错误')
            target+=low
            if r['类别'] not in ('工具','装配耗材') and rid!='Y04':work+=cash
            if not rid.startswith('B'):continue
            sku=r['立创编号']; skus.append(sku)
            offer=bom[sku]
            spec=specs[rid]
            check((r['立创编号'],r['名称'],r['封装'],r['料号或规格'],r['单台用量'],r['板上位号'])==(spec['商品编号'],spec['设计值'],spec['设计封装'],spec['订货料号'],spec['每台净需'],spec[v+'板上位号']),rid+' 选型复核单不对应')
            if v=='S':check(r['板外手焊']==spec['S板外位号'],rid+' S 离板数量错')
            check(minimum==int(net[sku]['采购数量']),sku+' 净采购数量不一致')
            check(r['料号或规格']==offer['料名'],sku+' 名称不一致')
            check(qty==int(shopping[sku]['采购数量'])==int(offer['按倍率取整粒数']),sku+' 计划数量不一致')
            check(qty<=int(offer['库存快照']) and qty%int(offer['convesionRatio'])==0,sku+' 库存或倍率不符')
            check(D(offer['含余料估计元'])==cash,sku+' 小计不符')
            if r['位号或用途']=='K1–K12 轴体':
                check(minimum==12 and sku=='C49234237','轴体错误')
                continue
            pb=r['板上位号'].split(',') if r['板上位号'] else []
            off=r['板外手焊'].split(',') if r['板外手焊'] else []
            check(len(pb)+len(off)==minimum==int(offer['单台净用']),sku+' 位号数不一致')
            for k in pb+off:
                comp=(objects if k in pb else full)[k]
                check((comp['value'],comp['pkg'])==(r['名称'],r['封装']),k+' 电路封装/值有改动')
            allpb+=pb;alloff+=off
        check(Counter(allpb)==Counter(want),v+' 板上位号漏记或重复')
        check(Counter(alloff)==Counter(absent),v+' 板外位号不一致')
        check(Counter(skus)==Counter(list(bom)),v+' 料号漏记或重复')
        check(len(allpb)+len(alloff)==len([k for k in (objects if v=='C' else full) if valid_ref(k)]),v+' 整机电子元件数量不一致')
        check('TP3' not in objects,v+' TP3 不应在新版接线表')
        for k,nets in [('R29',{'HDM','C3_DM'}),('R30',{'HDP','C3_DP'})]:
            check({p['net'] for p in pcb['pads'] if p['ref']==k}==nets,k+' USB 网络不匹配')
        for k,nets in (('Q1',['START','GND','SYS_EN']),('Q2',['RAW_OC_N','GND','OC_DIS']),('U9',['','OC_RC','GND','OC_N','H33']),('R31',['VBUS','SYS_EN']),('R32',['GND','START'])):
            check([p['net']for p in pcb['pads']if p['ref']==k]==nets,k+' 启动网络不一致')
        for k,x in objects.items():
            if x['value']=='100u/10V':
                check({p['net']for p in pcb['pads'] if p['ref']==k}=={'GND','PORT5'},k+' 端口储能网络有改动')
        if v=='C':full=objects
        if v=='S':
            for j,nets in [('J5',['SW1','SW5','SW9','COL0']),('J6',['GND','V5','DI9','DI13'])]:
                pins={p['pin']:p['net'] for p in pcb['pads']if p['ref']==j}
                check([pins[str(i)] for i in range(1,5)]==nets,j+' 接线网络变动')
        def check_pins(ref,value):
            pins={p['pin']:p['net'] for p in pcb['pads'] if p['ref']==ref and p['plated']}
            compare=value if isinstance(value,dict)else{str(i+1):net for i,net in enumerate(value)}
            check(pins==compare,ref+' 引脚或网络有变化')
        check_pins('TP4',['GND','C3_RX0','C3_TX0','C3_EN','C3_BOOT','V33'])
        check_pins('Q1',['START','GND','SYS_EN'])
        check_pins('Q2',['RAW_OC_N','GND','OC_DIS'])
        check(objects['Q1']['side']==0 and objects['Q2']['side']==1,'Q1 Q2 正反面有变化')
        for k in ['C13','C36','C37']:check_pins(k,['V33','GND'])
        check_pins('TVS1',['HUP','GND','HUM','HUM','VBUS','HUP'])
        check_pins('TVS2',['HCM','GND','HCP','HCP','TYPE5','HCM'])
        check_pins('TVS3',['HAM','GND','HAP','HAP','PORT5','HAM'])
        check_pins('J3',{'1':'PORT5','2':'HAM','3':'HAP','4':'GND','SH1':'GND','SH2':'GND'})
        for k,vbus,cc,data in [('J1','VBUS','CCU','HU'),('J2','TYPE5','CCC','HC')]:
            check_pins(k,{'A1B12':'GND','A12B1':'GND','A4B9':vbus,'A9B4':vbus,'A5':cc+'1','B5':cc+'2','A6':data+'P','B6':data+'P','A7':data+'M','B7':data+'M','A8':'','B8':'',**{f'SH{i}':'GND'for i in range(1,5)}})
        j={p['pin']:p for p in pcb['pads']if p['ref']=='J3'}
        check(all(j[k]['drill']==.9 for k in '1234')and all(j[k]['drill']==2.3 for k in ['SH1','SH2'])and round(abs(j['SH1']['y']-j['SH2']['y']),3)==13.1,'J3 孔径或孔距待复核')
        check_pins('R9',['CCU1','GND'])
        check_pins('R10',['CCU2','GND'])
        check_pins('U6',['PORT5','PORT5','GND','PORT5','RAW_OC_N','','','IREF','CCC1','GND','CCC2','TYPE5','GND'])
        print(v+' 36 料号覆盖、TP4、J1–3、三路 ESD、Q1/2、U6、C13/36/37 的设计网络一致。')
        edges=pcb['edge']
        dims=' × '.join(str(round(max(a)-min(a),2))for a in zip(*edges))+' mm'
        check(dims in these['P01']['料号或规格'],v+' 板框已变化')
        check(int(these['M02']['单台用量'])==(15 if v=='C' else 14),v+' 紧固件数量错误')
        check(int(these['M03']['单台用量'])==6,v+' 脚贴数量错误')
        check(sum(r['类别']=='物流' for r in these.values())>=6,v+' 少列运费')
        print(f'{v}  外框 {dims}，板上 {len(allpb)}，板外 {len(alloff)}，另购轴体 12。非采购位号 {len(objects)-len(want)}，焊盘与孔 {len(pcb["pads"])}。')
        desc='未经分单优化的整组全购估计' if D(these['P01']['预算整行元']) else '未含板费'
        print(f'   {desc} ¥{fee:.2f}，距参考额 ¥{200-fee:+.2f}。仅按当前输入计算。')
        for k,r in these.items():
            n=int(r['合单购买量'])
            check(n>=int(r['单台用量']) and n-int(r['单台用量'])==int(r['合单余量']),k+' 合单数量有误')
            check(money(n*D(r['合单预算单价元']))==D(r['合单预算整行元']),k+' 合单金额有误')
        fullcost=sum(D(r['合单预算整行元'])for r in these.values())
        materials=sum(D(r['合单预算整行元'])for r in these.values()if r['类别']!='工具')
        borrowed=sum(D(r['合单预算整行元'])for r in these.values()if r['类别']not in ('工具','装配耗材') and r['编号']!='Y04')
        print(f'   两店无券合单，工位焊材共享 ¥{borrowed:.2f}，仅借工具 ¥{materials:.2f}，全购 ¥{fullcost:.2f}。')
        ops=indexed([r for r in sheet(here/'焊接询价工序.csv')if r['板型']==v],'位号')
        check(set(ops)==want,'代焊工序遗漏位号')
        for k,r in ops.items():
            pads=[p for p in pcb['pads']if p['ref']==k and p['plated']]
            check(sum(p['z']!=2 for p in pads)==int(r['贴片焊盘数']) and sum(p['z']==2 for p in pads)==int(r['镀通孔数']),k+' 焊点统计错误')
            check(k in these[r['采购编号']]['板上位号'].split(','),k+' 焊接询价对应料号错误')
            check((objects[k]['side']==1)==(r['安装面']=='反面'),k+' 安装面需更新')
        print(f"   代焊询价统计的贴片焊盘 {sum(int(r['贴片焊盘数'])for r in ops.values())}，镀通孔 {sum(int(r['镀通孔数'])for r in ops.values())}。")
        if v=='C':
            orders=sheet(here/'C无券合单分组.csv')
            all_codes=[]
            for d in orders:
                codes=d['明细编号'].split()
                all_codes.extend(codes)
                fee=D(d['目标物流元'])
                if d['物流编号']:
                    all_codes.append(d['物流编号'])
                    check(fee==D(these[d['物流编号']]['合单预算整行元']),'C 物流金额不一致')
                check(sum(D(these[k]['合单预算整行元'])for k in codes if not k.startswith('T'))==D(d['预算货款元'])==D(d['含邮预估元'])-fee,'C 分组金额不一致')
            check(Counter(all_codes)==Counter(list(these)) and sum(D(d['含邮预估元'])for d in orders)==materials,'C 分组编号遗漏或费用不一致')
            lc=indexed(sheet(here/'合单立创29项.csv'),'商品编号')
            sh=indexed(sheet(here/'合单圣禾堂7项.csv'),'编号')
            main=indexed(sheet(here/'C无券合单清单.csv'),'编号')
            savings=indexed(sheet(here/'C小批省钱询价.csv'),'编号')
            check(set(main)==set(these)==set(savings),'C 分表编号不齐')
            check(len(lc)==29 and len(sh)==7,'两店料号数错误')
            for k,r in these.items():
                for bundle in (main,savings):
                    check(all(r[key]==z for key,z in bundle[k].items()if key in r),k+' C 表内容不一致')
                if not k.startswith('B'):continue
                if k in sh:check(all(z==r[key]for key,z in sh[k].items()),k+' 圣禾堂合单不一致')
                else:check(r['合单购买量']==lc[r['立创编号']]['采购数量'],k+' 立创合单不一致')
            check(sum(D(d['借工位自购焊材计入元'])for d in main.values())==materials,'C 合单总价错误')
        raw_target=target-D(these['P01']['降本目标整行元'])+D(these['P01']['预算整行元'])
        print(f'   共享工位及焊材、整组无券 ¥{work:.2f}，小批无板券 ¥{raw_target:.2f}。')
        if v=='S':print(f'   仅假设板券实际减免 ¥{raw_target-target:.2f} 时，小批询价目标 ¥{target:.2f}，需核实板券及足量成交。')
        print('   placement.json SHA-256 '+hashlib.sha256(path.read_bytes()).hexdigest())
    detail=indexed(sheet(here/'小批询价.csv'),'编号')
    check(set(detail)==set(these),'S 小批询价清单编号有变化')
    for k,r in detail.items():
        check(all(these[k][p]==v for p,v in r.items()),'S 小批询价表和主表不符 '+k)
    groups=sheet(here/'S分单核价.csv')
    sum_shipping=Counter()
    all_ids=[]
    for order in groups:
        ids=order['明细编号'].split()
        all_ids+=ids
        amt=sum(D(these[k]['降本目标整行元'])for k in ids)
        ship=D(order['运费分配目标元'])
        if order['运费编号']:sum_shipping[order['运费编号']]+=ship
        check(amt==D(order['若板券减足询价元']) and amt+ship==D(order['有板券含邮目标元']),'每店金额有误')
    check(Counter(all_ids)==Counter(k for k in these if not k.startswith('Y')),'S 分单漏号或重复')
    check(all(sum_shipping[k]==D(a['降本目标整行元'])for k,a in these.items()if k.startswith('Y')),'S 分单运费有误')
    check(sum(D(r['无板券含邮目标元']) for r in groups)==raw_target and sum(D(r['有板券含邮目标元']) for r in groups)==target,'分单金额与主表不一致')
    backup=indexed(sheet(here/'圣禾堂同店备件另案.csv'),'编号')
    check(set(backup)=={'B06','B08','B10','B15','B30','B34','B36'},'备件核对表有误')
    for k,r in backup.items():
        n=int(r['试装另案购量'])
        check(r['物料']==these[k]['料号或规格'] and r['适配位号']==these[k]['位号或用途'],'备件料号错配 '+k)
        check(n-int(these[k]['单台用量'])==int(r['余料']) and n>=int(these[k]['单台用量']),'备件另案数量不足 '+k)
        check(D(r['另案整行元'])==money(D(r['含税单价元'])*n) and D(r['小批原额元'])==D(these[k]['降本目标整行元']),'备件另案金额有误 '+k)
    print(f'S 分单 {len(groups)} 组，与主表逐项相符。同店备件另案 {len(backup)} 个料号，仅供单独比较。')
    components=sheet(here/'分色代打询价.csv')
    variants=sheet(root/'结构'/'分色排版'/'各套用量.csv')
    check(len(variants)==4 and len(components)==28,'分色代打询价组合数有误')
    for g in variants:
        details=[r for r in components if (r['板型'],r['键帽'])==(g['板型'],g['键帽'])]
        check([int(r['件数']) for r in details]==[2,11,3,12,1,6,4],'单套打印分组有误')
        check(all((root/'结构'/r['文件位于结构文件夹']).is_file() for r in details),'分色打印文件不齐')
        check(abs(sum(D(r['成品实心克']) for r in details[:5])-D(g['成品实心 g']))<D('.01'),'单套打印质量变化')
        check(D(g['合计估算 g'])<=D(these['M01']['降本询购量']),'请增加打印余量')
    print('分色代打四种选项均为 29 件成品、10 件试样。按理论用量核对，待实际切片。')
    route=root/'结构'/'核验'
    paths=sheet(route/'S版手焊路径.csv')
    cuts=sheet(route/'S版分支裁线.csv')
    tails=[r for r in cuts if r['类型']=='单根短尾']
    targets={'K5.1','K9.1','L9.4','L5.4','L9.2','L5.2'}
    check(len(tails)==6 and {r['起点'] for r in tails}==targets and
          all(r['终点']=='T-'+r['起点'] and int(r['初裁 mm'])==20 for r in tails),'A6 六根短尾位置或长度不符')
    links=Counter((r['网名'],r['端一'],r['端二']) for r in paths)
    actual=Counter((r['网名'],r['起点'].removeprefix('T-'),r['终点'].removeprefix('T-')) for r in cuts if r['类型']!='单根短尾')
    check(len(links)==16 and links==actual,'A3 连接关系与 A6 实际接线不符')
    ends=Counter(r[k] for r in cuts for k in ('起点','终点'))
    check(len(ends)==32 and all(n==(3 if t.startswith('T-') else 1) for t,n in ends.items()),'应有 26 个单线端子和 6 个三线接点')
    total=sum(int(r['初裁 mm']) for r in cuts)
    check(len(cuts)==22 and total==754 and total<=1000,'需重算 A6 手焊线材')
    print(f'S 版 A3 仅示 {len(links)} 条连接关系，实际按 A6 初裁 {len(cuts)} 段，共 {total} mm，含 {len(tails)} 根 20 mm 短尾，单独备线 1 m。')
    print('通过本地采购表一致性检验。未验证商家当前库存、价格、兼容性、装配结果或优惠资格。')
    if not file:return
    got=sheet(file)
    check(len({r['方案'] for r in got})==1,'一次仅核对同一方案')
    v=got[0]['方案']
    check(v in ('C','S'),'未知方案')
    quoted=indexed(got,'编号'); orig=indexed([r for r in rows if r['方案']==v],'编号')
    check(set(quoted)==set(orig),'漏项或错项')
    total=D(0)
    for key,r in quoted.items():
        spec=orig[key]
        check(r['名称']==spec['名称'] and r['料号或规格']==spec['料号或规格'],key+' 名称或规格变动')
        check(r['已核对']=='是',key+' 未核对')
        check(re.fullmatch(r'\d+',r['实际数量']) and int(r['实际数量'])>=int(spec['单台用量']),key+' 实购数量不足')
        check(re.fullmatch(r'\d+(?:\.\d{1,2})?',r['整行实付元']),key+' 整行实付格式错误')
        amt=D(r['整行实付元'])
        check(amt>0 or r['零元说明'].strip(),key+' 零元须写明依据')
        total+=amt
    print(f'逐行录入的含运首购金额 ¥{total:.2f}，差额 ¥{200-total:+.2f}。')
    print(('录入金额高于 200 元参考额。'if total>200 else '录入金额在 200 元参考额内。')+'仅检验算术及录入完整性，不代表价格真实或已下单。')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',nargs='?',type=Path,help='网页导出的整单核价 CSV')
    try: main(parser.parse_args().file)
    except (KeyError,IndexError,ValueError,OSError,ArithmeticError) as exc:
        raise SystemExit('未通过 · '+str(exc))
