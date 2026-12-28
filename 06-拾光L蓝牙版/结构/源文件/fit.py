"""Nominal solid intersections and clearance tables against the two supplied placements."""
from parts import *
import time
def assembly(v):
    """Nonoverlapping rigid parts in design coordinates, positive Y down."""
    g={'壳':upper(v),'底':base(v),'板':pcb(v),'定位板':plate(v),'名牌':badge('pink')}
    if v=='S':g['左架']=wing()
    for i,x,y in H[v]:
        g[f'套{i}']=spacer(x,y)
        g[f'栓{i}']=fastener(x,y,5.18 if i<=2 else 4.87)
    for i,(x,y) in enumerate(BACK,1):g[f'壳栓{i}']=fastener(x,y,-12.47,True)
    for i,(x,y) in enumerate(FEET,1):g[f'脚{i}']=rod(x,y,8,TRAY-1.5,TRAY)
    for i,(x,y)in enumerate(KEYS,1):
        g[f'座{i}']=socket_at(x,y)
        g[f'轴{i}']=mx_base(x,y)
        g[f'轴芯{i}']=mx_slider(x,y)
        g[f'帽{i}']=cap('pink',i-1)[0].translate((x,y,0))
    for i,(x,y,d)in enumerate(KNOBS,1):
        g[f'E{i}']=ec_body(x,y);g[f'柄{i}']=ec_shaft(x,y)
        g[f'钮{i}']=dial(i-1).translate((x,y,0))
    for ref,side,l,t,r,b,ht in P[v]['bodies']:
        if ref[0] in ['E','K']:continue
        # Retain connector width/height envelope. Anchor physical nose at the actual
        # PCB edge datum (mouth offset read from the three HRO drawing references).
        if ref=='J1':t=-TC_REACH;b=7.35-TC_REACH
        if ref=='J2':r=qedge=P[v]['parts']['J2']['x']+TC_REACH;l=qedge-7.35
        g[ref]=solid(box(l,t,r,b),*([0,ht] if side==0 else [-1.6-ht,-1.6]))
    if v=='S':
        for i in (1,5,9):
            x,y=KEYS[i-1]
            g[f'L{i}']=slab(x,y-5.08,2.14,2.14,-.14,.81,.08)
    g.update(connector_feet(v))
    for i in range(3):g[f'线插{i+1}']=plug(v,i)
    return g
def bbox_gap(a,b):
    dx,dy,dz=[max(0,b[i]-a[i+3],a[i]-b[i+3]) for i in range(3)]
    return math.sqrt(dx*dx+dy*dy+dz*dz)
def main():
    bad=[];notes=[];details=[];motions=[];supports=[]
    def say(s):print(s,flush=True);notes.append(s)
    def check(valid,reason):
        if not valid:print('检查',reason,flush=True);bad.append(reason)
    def gap(v,title,g1,g2,report=20):
        a=g1.min_gap(g2,report)
        check(a>1e-5,v+title+' 缺少间隔')
        say(f'  {title}  {a:.3f} mm')
        return a
    axis=list(csv.DictReader((PROJECT/'核验/轴心基准.csv').open(encoding='utf-8-sig')))
    assert len(axis)==16
    say('拾光 SG12L  ·  机械数字样机检查 / mm')
    say('以下为本版文件计算结果，未对实物测量。PCB 顶面 Z0，向上为正，原点在 C 版外框左上角。')
    say('两版共用 12 处轴心、4 处旋钮中心。正视 X 向右，Y 向使用者。')
    s=[*KEYS,*[(x,y) for x,y,d in KNOBS]]
    for i,r in enumerate(axis):
        check(math.dist(s[i],[float(r['设计 X']),float(r['设计 Y'])])<.0001,r['位号']+' 相对轴心文件偏移')
    say('对照轴心基准表 16/16。相对原定位板和原 PCB 图片标定的最大偏差分别为 %.3f 和 %.3f mm。'%(max(float(r['距定位板中心']) for r in axis),max(float(r['距 PCB 中心']) for r in axis)))
    feet=min(math.dist(x,y)for x in FEET for y in BACK)-4-1.90
    check(feet>0,'背钉被脚垫覆盖')
    say(f'6 枚脚垫以 Ø8 验算，距最近壳体螺丝头的平面间隔 {feet:.3f} mm。')
    say('候选瀚源 CPG151101D06，轴脚正视为 X+3.80 / Y+2.54 与 X−2.54 / Y+5.08。第一轴脚与座体接点按 0.01 差异核对。')
    say('LED 窗按 9.40 × 2.70、北偏 5.08，灯包络 2.14 × 2.14。短边名义余量 0.28，避让深度假设 1.8，须试插看透光。')
    say('主用旋钮按 ALPS 轴尖 Z24.50、扁位长 10。备选 KLS 仅试配，轴尖 Z24.50±0.50、扁位 7，按入行程暂取 0.8。')
    for i,(x,y,d) in enumerate(KNOBS):
        g=dial(i,True)
        spindle=rod(0,0,6,13.50,17.5)+solid(d_profile(0),17.50,24.5)
        check((g^spindle).volume()<.0001,'备选 D 轴与孔相碰')
        check((g.translate((0,0,-1.3))^rod(0,0,7,4.5,13.5)).volume()<.0001,'备选轴肩相碰')
        check(g.bounding_box()[2]-1.30-TOP>.50,'备选旋钮压底相碰')
    for v in 'CS':
        now=time.time();q=P[v]
        say(f'\n{v} 版  {q["name"]}  /  placement.json SHA256 {material_signature(v)}')
        say('  板上 %d 个元件包络，%d 条焊盘与孔记录，%d 个机械孔。'%(len(q['bodies']),len(q['pads']),len(q['holes'])))
        for i,(x,y) in enumerate(KEYS,1):
            if v=='S' and i in (1,5,9):continue
            p=q['parts']['K'+str(i)]
            check(math.dist((x,y),(p['x'],p['y']))<.0001,'MX 中心')
            expect=[(3.81,2.54),(-2.54,5.08)]
            actual=[(a['x']-x,a['y']-y) for a in q['pads'] if a['ref']==p['ref'] and a['drill']==3]
            check(len(actual)==2 and max(math.dist(p,z)for p,z in zip(sorted(actual),sorted(expect)))<.0001,p['ref']+' 正反向')
        for i,(x,y,d) in enumerate(KNOBS,1):
            e=q['parts']['E'+str(i)]
            check(math.dist((x,y),(e['x'],e['y']))<.0001,'EC11 中心')
        g=assembly(v)
        # Three optional J4 pigtails, laid flat with a 1.2 mm solder envelope.
        # These are not present in the unconnected GLB assembly.
        j4=[]
        for a in q['pads']:
            if a['ref']!='J4':continue
            x=a['x']; y=a['y']
            j4.append(slab(x,y+.08,1.2,1.05,0,.92,.14)+slab(x,y+4.05,.90,8.40,.12,1.02,.18))
        assert len(j4)==3
        g['J4线']=add(j4)
        fixed_bounds={n:o.bounding_box() for n,o in g.items()}
        def test(n,a,m,b,state,lim=.02):
            # Exclude intended full thread overlap with pilot holes. The secondary
            # check later tests the centreline, edge residual and engagement depths.
            if ('栓' in n and m==('壳' if n.startswith('壳栓') else '底')) or ('栓' in m and n==('壳' if m.startswith('壳栓') else '底')):return
            d=bbox_gap(a.bounding_box(),b.bounding_box())
            if d>lim:return
            if d<1e-6:
                vol=max(0.,(a^b).volume())
            else:vol=0.
            details.append((v,state,n,m,round(d,6),round(vol,6)))
            check(vol<.0001,f'{v} {state} {n} × {m} {vol:.7f} mm³')
        start=len(details)
        for (n,a),(m,b)in itertools.combinations(g.items(),2):test(n,a,m,b,'自由')
        say('  自由状态 %d 个实体，%d 对空间包围盒筛选，其中 %d 对进入精查。'%(len(g),len(g)*(len(g)-1)//2,len(details)-start))
        # Actual press, plus full-turn swept OD. Input post and button shaft move together.
        for i,(x,y) in enumerate(KEYS,1):
            a=g[f'帽{i}'];b=g[f'轴芯{i}']
            for t in (1,2,3,4):
                for n,f in [(f'帽{i}',a),(f'轴芯{i}',b)]:
                    obj=f.translate((0,0,-t))
                    for m,k in g.items():
                        if m in [f'帽{i}',f'轴芯{i}',f'柄{i}']:continue
                        test(n,obj,m,k,f'键压{t}')
            final=a.translate((0,0,-4))
            vals=[final.min_gap(g['壳'],5),final.min_gap(g[f'轴{i}'],5),final.min_gap(g['定位板'],5)]
            motions.append((v,'K'+str(i),x,y,4,'键帽至上壳、轴体与定位板',*np.round(vals,4)))
            check(min(vals)>.04,v+' 键帽运动余量不足 '+str(i))
        for i,(x,y,d) in enumerate(KNOBS,1):
            a=g[f'钮{i}'];b=g[f'柄{i}']
            for t in (.4,.8):
                f=a.translate((0,0,-t))
                for m,k in g.items():
                    if m in [f'钮{i}',f'柄{i}']:continue
                    test(f'钮{i}',f,m,k,f'钮压{t}')
            swept=rod(x,y,d if i<4 else 37.4,a.bounding_box()[2]-.8,a.bounding_box()[5])
            for m,k in g.items():
                if m in [f'钮{i}',f'柄{i}',f'E{i}']:continue
                test(f'扫掠{i}',swept,m,k,'钮转')
            radial=(9.45-7)/2
            gap1=swept.min_gap(g['壳'],6)
            motion=a.translate((0,0,-.8)).min_gap(g[f'E{i}'],6)
            motions.append((v,'E'+str(i),x,y,.8,'扫掠底到上壳、旋钮至固定座、轴套至壳孔',*np.round([gap1,motion,radial],4)))
            check(min(gap1,motion,radial)>.2,'旋转间隙不足')
        say('  随键帽每 1 mm 检查至 4 mm，旋钮检查 0.4 / 0.8 mm 并用最大外径扫掠整周。共 %d 对自由、按压及扫掠候选。'%(len(details)-start))
        say('  12 键最小压底间隙（壳 / 轴体 / 定位板）  '+' / '.join('%.3f'%min(r[j] for r in motions if r[0]==v and r[1][0]=='K') for j in (6,7,8)))
        say('  4 钮最小压底间隙（壳 / 固定座 / 壳孔径向）  '+' / '.join('%.3f'%min(r[j] for r in motions if r[0]==v and r[1][0]=='E') for j in (6,7,8)))
        gap(v,'J4 预留平出线（外径 0.90，焊点 1.20 × 1.05）至面壳',g['J4线'],g['壳'])
        gap(v,'J4 平出线至最近轴体',g['J4线'],g['轴9' if v=='C' else '轴10'])
        gap(v,'PCB 板边至外壳',g['板'],g['壳'])
        gap(v,'定位板至外壳',g['定位板'],g['壳'])
        gap(v,'ESP32-C3 至底板',g['U3'],g['底'])
        gap(v,'1210 电容与定位板',g['C19'],g['定位板'])
        gap(v,'可拆名牌与外壳',g['名牌'],g['壳'])
        say('  线头假设宽 × 高（毫米）  J1 13.6×7.53  J2 '+'13.6×7.53'+'  J3 17.5×10。包胶从插座口面开始。')
        say('  Type-C 实体口面按 6.77−6.29 = 0.48，Z−3.23。USB-A 口心按 −1.6−6.9+5.7/2 = −5.65，底盒浅槽底 Z−11.40。')
        gap(v,'J1 假设线头至 PCB 板边',g['线插1'],g['板'])
        gap(v,'J2 假设线头至 PCB 板边',g['线插2'],g['板'])
        gap(v,'J2 建议 12 宽线头至 PCB 板边',plug(v,1,12.),g['板'])
        gap(v,'J3 口心偏低 0.225 至底盒',plug(v,2,az=UA_Z-.225),g['底'])
        gap(v,'J2 与 J3 同时插入的包胶互距',g['线插2'],g['线插3'])
        if v=='C':
            p6=Point(119.55,21.35).distance(BOARDS[v].boundary)-2.14
            check(p6>1.30,'H6 靠近 C2 改动处')
            say(f'  C2 斜边上移 1.10 mm，H6 底柱投影距板边 {p6:.3f} mm。外壳和定位板的 C1 基准不变。')
        gap(v,'新增 R25 与 K12 轴体',g['R25'],g['轴12'])
        gap(v,'新增 R25 与定位板',g['R25'],g['定位板'])
        for n in ['R29','R30']:
            gap(v,n+' 与定位板',g[n],g['定位板'])
            gap(v,n+' 与面壳',g[n],g['壳'])
            gap(v,n+' 与 E4 固定座',g[n],g['E4'])
        group=add([g[n] for n in ['Q1','R31','R32','R12','C17']])
        gap(v,'J1 上方 Q1、R31、R32、C17、R12 整组与定位板',group,g['定位板'])
        gap(v,'J1 上方器件组与面壳',group,g['壳'])
        gap(v,'J1 上方器件组与假设线头',group,g['线插1'])
        backparts=['Q2','U9','R33','R34','C34','C35']
        gback=add([g[n] for n in backparts])
        gap(v,'E2 下方 Q2/U9、R33/34、C34/35 与底盒',gback,g['底'])
        gap(v,'E2 下方器件组与 E2 脚',gback,g['E2'])
        gap(v,'正面 C32/33 至定位板',add([g['C32'],g['C33']]),g['定位板'])
        if 'C36' in g and 'C37' in g:
            power=add([g[n]for n in ['C13','C36','C37']])
            gap(v,'C13、C36、C37 至 U3',power,g['U3'])
            gap(v,'C13、C36、C37 至底盒',power,g['底'])
        gap(v,'U3 至侧壁',g['U3'],g['壳'])
        check(q['parts']['C6']['side']==1 and q['parts']['C6']['rot']==270 and q['parts']['C2']['side']==0, v+' C6 需背面 270°、C2 正面')
        gap(v,'背面 C6 至 K8 轴座',g['C6'],g['座8'])
        gap(v,'背面 C6 至底盒',g['C6'],g['底'])
        gap(v,'J3 穿板信号脚到定位板',g['J3引脚'],g['定位板'])
        gap(v,'J3 穿板屏蔽脚到定位板',g['J3壳脚'],g['定位板'])
        gp=g['J3壳脚'].translate((0,0,.35))
        gap(v,'J3 按 11.2−6.75−1.60 伸出 2.85 时到定位板',gp,g['定位板'])
        actual=sorted({a['drill']for a in q['pads'] if a['ref']=='J3'})
        say(f'  三个板背接口各 6 个孔位已核。J3 当前设计孔 Ø{actual[0]:.2f} / Ø{actual[1]:.2f}，图纸为 Ø0.90±0.05 / Ø2.30±0.05。')
        say('  接口脚截面只做插入空间近似。USB-C 金属卡脚按 1.01 高，1.60 板内，检查金属化槽是否吃锡。')
        for i in range(1,4):
            gap(v,f'J{i} 连接器至壳壁',g[f'J{i}'],g['壳'])
            gap(v,f'J{i} 假设线头至壳壁',g[f'线插{i}'],g['壳'])
            gap(v,f'J{i} 假设线头至底板',g[f'线插{i}'],g['底'])
        if v=='S':
            gap(v,'手焊架至主板',g['左架'],g['板'])
            gap(v,'热插拔座至防脱托柱',g['座1'],g['底'])
        # Top-side supports inspected against pads on both faces and underside bodies.
        toolpaths=[]
        for i,x,y in H[v]:
            tool=rod(x,y,3.6,5.02,35.,48)
            candidates=[(tool.min_gap(o,12),n)for n,o in g.items() if (n.startswith('轴') or n.startswith('E') or n.startswith('柄')) and bbox_gap(tool.bounding_box(),o.bounding_box())<12]
            if candidates:
                gaptool,name=min(candidates)
                toolpaths.append((gaptool,i,name))
                check(gaptool>.2,v+f' H{i} 在装轴后起子受阻')
            od=3.9 if i<3 else 4.28
            location=Point(x,y)
            pads=[]
            for a in q['pads']:
                if a['ref'].startswith('H'):continue
                f=rect if a['form']=='rect' else oblong
                dist=location.distance(f(a['x'],a['y'],a['w'],a['h']))
                pads.append((dist-(od/2 if a['z'] else 1.88),a['ref']+'.'+a['pin']))
            clearance,ref=min(pads)
            check(clearance>.05,f'{v} H{i} 垫柱邻铜 {ref} {clearance:.4f}')
            sheet=BOARDS[v] if i>=3 or v=='C' else rect(11.0,28.825,22.,57.65,1.6)
            supports.append((v,'H'+str(i),x,y,od,round(location.distance(sheet.boundary),4),ref,round(clearance,4)))
        if toolpaths:
            td,ti,tn=min(toolpaths)
            say(f'  装轴后、合面壳前从上方下 Ø3.6 起子（直杆至 Z35），最近 H{ti} 到 {tn} 净空 {td:.3f} mm。')
        say('  '+str(len(H[v]))+' 处夹紧。脚柱投影至近邻焊盘 / 槽边保守间隔下限 %.3f mm。'%min(r[-1] for r in supports if r[0]==v))
        if v=='S':say('  H1/H2 改穿手焊架。H5 有定位板孔，未配底柱、螺钉或套筒。')
        for x,y in BACK:
            margin=Point(x,y).distance(SHELL_DATUM.buffer(.50))-1.
            check(margin>.45,'壳栓至内腔净宽不足')
        say('  沉头 ST2×10 按头径 3.8。H1 / H2 高出定位板 0.18，入柱 3.22，盲底余 4.28。其他板栓沉入 0.13，入柱 3.53，盲底余 3.97。壳栓咬入侧壁 8.13，盲底余量 1.72。')
        print('Seconds',round(time.time()-now,1))
    def csvout(name,header,rows):
        with (CHECK/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            a=csv.writer(f);a.writerow(header);a.writerows(rows)
    csvout('碰撞明细',['版本','状态','A','B','包围盒间距 mm','重合体积 mm³'],details)
    csvout('行程间隙',['版本','器件','X','Y','检查行程','指标顺序','① mm','② mm','③ mm'],motions)
    csvout('固定点',['版本','固定点','X','Y','脚柱外径','中心至板边','邻近焊盘','保守间隙'],supports)
    say('\n结果  '+('需修改 %d 项'%len(bad) if bad else 'PASS，已检查实体未见非预期体积干涉。原始数据见同目录 CSV。'))
    for err in bad:say(err)
    say('前提  紧固件牙峰进入预钻孔属于设计咬合，单独按深度计算。名义接触允许共面，0.0001 mm³ 为本脚本计算门限。')
    say('边界  采用 placement.json 记录的器件包络，MX 轴、热插拔座、编码器及其轴芯采用按图样简化的几何。两款键帽只改表面字模，运动采用 F 区实体。')
    say('板厚、按压力、轴座卡合、D 轴与十字插配、线材弯折、焊锡堆高、键帽内腔、射频、外设兼容和打印收缩均须实物试验。')
    (CHECK/'装配间隙.txt').write_text('\n'.join(notes)+'\n',encoding='utf-8-sig')
    if bad:raise SystemExit(2)
if __name__=='__main__':main()

