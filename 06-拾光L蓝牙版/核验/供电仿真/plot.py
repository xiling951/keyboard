"""Render documented, selected HSPICE .print waveforms from positive-time samples only."""
import csv,gzip,json,math
from pathlib import Path
from html import escape
ROOT=Path(__file__).resolve().parent
cases=json.loads((ROOT/'measures.json').read_text('utf8'))
palette=['#006951','#386fc7','#d84937','#9c5fab']
ink='#123b36';dim='#4a6661';border='#d8e3db'
def render(deck,title,caption,labels,panels,foot):
    records={name:[]for name in labels}
    with gzip.open(ROOT/(deck+'.csv.gz'),'rt',encoding='ascii')as src:
        lines=csv.reader(src);headers=next(lines)
        for row in lines:
            if row[0] in records:records[row[0]].append(tuple(map(float,row[1:])))
    assert all(records.values())
    raw=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1270" viewBox="0 0 1440 1270">',
      '<style>text{font-family:"Microsoft YaHei",sans-serif}polyline{fill:none;stroke-linejoin:round;stroke-linecap:round}</style>']
    def box(x,y,w,h,c,r=0):
        raw.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
    def txt(x,y,t,sz=20,c=ink,a='start',wt=500):
        raw.append(f'<text x="{x}" y="{y}" fill="{c}" font-weight="{wt}" text-anchor="{a}" font-size="{sz}">{escape(t)}</text>')
    def line(x,y,u,v,c=border,w=1,dash=''):
        raw.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash or "none"}"/>')
    box(0,0,1440,1270,'#f3f4ed');box(0,0,1440,137,ink)
    txt(47,56,title,34,'#fff','start',700);txt(47,103,caption,21,'#d5ede4')
    txt(1385,54,'SG12L   /   C5     ·     HSPICE',20,'#abdcd0','end',700)
    for i,(n,name)in enumerate(labels.items()):
        ox=51+i*346
        box(ox,166,31,6,palette[i],3);txt(ox+41,176,n+'  '+name,19,ink,'start',600)
    for idx,(col,label,axis,xt,yt,mult,ref) in enumerate(panels):
        upper=208+idx*320;left=121;right=1355;top=upper+60;bottom=upper+267
        box(38,upper,1364,303,'white',14)
        txt(63,upper+34,label,23,ink,'start',700)
        txt(right,upper+34,axis,17,dim,'end')
        def x(t):return left+(t-xt[0])*(right-left)/(xt[-1]-xt[0])
        def y(a):return bottom-(a-yt[0])*(bottom-top)/(yt[-1]-yt[0])
        for a in yt:
            line(left,y(a),right,y(a));txt(left-12,y(a)+6,f'{a:g}',17,dim,'end')
        for t in xt:
            line(x(t),top,x(t),bottom);txt(x(t),bottom+23,f'{t:g}',17,dim,'middle')
        if ref is not None:
            line(left,y(ref),right,y(ref),'#b88018',2,'7 5')
            txt(left+459,upper+34,f'虚线  {ref:g} V',17,'#9a6312')
        raw.append(f'<defs><clipPath id="p{idx}"><rect x="{left-2}" y="{top-2}" width="{right-left+4}" height="{bottom-top+4}"/></clipPath></defs><g clip-path="url(#p{idx})">')
        for i,n in enumerate(labels):
            param=cases[deck][str(int(n[1:]))]['params_SI']
            shift=(101.2+param['gap']*1000 if deck[0]=='A' else 1 if deck[0]=='B' else 0)
            points=[]
            for rec in records[n]:
                t=rec[0]*1000-shift;a=rec[headers.index(col)-1]*mult
                if xt[0]-1e-6<=t<=xt[-1]+1e-6:points.append((x(t),y(a)))
            assert len(points)>10
            # Thin by retaining the first, highest, lowest and last point per screen column.
            groups={}
            for j,k in enumerate(points):groups.setdefault(math.floor(k[0]),[]).append(j)
            keep=set()
            for js in groups.values():
                keep.update((js[0],js[-1],max(js,key=lambda j:points[j][1]),min(js,key=lambda j:points[j][1])))
            pts=' '.join(f'{points[j][0]:.2f},{points[j][1]:.2f}'for j in sorted(keep))
            dash=['none','15 3','10 4','5 5'][i]
            raw.append(f'<polyline stroke="{palette[i]}" stroke-width="3.2" stroke-dasharray="{dash}" points="{pts}"/>')
        raw.append('</g>')
    txt(51,1201,foot,19,ink)
    txt(51,1240,'仅为行为模型。按 HSPICE 正时间样本绘制，重合曲线可能互相遮挡。精确数值和参数以同名 CSV 与 .sp 为准。',18,dim)
    raw.append('</svg>')
    (ROOT/(deck+'.svg')).write_text('\n'.join(raw)+'\n',encoding='utf-8')
a='距第二次上升沿起点 / ms'
b='距 U5 使能 / ms'
c='仿真时间 / ms'
render('A_replug','A    快速重插与输入延时','四次计算均以第二次插入对齐。VBUS 强制掉到 0 V，栅极模型参数为 1.8 V。',{'A2':'断开 5 ms','A3':'断开 15 ms','A4':'断开 20 ms','A6':'断开 50 ms'},[
('gate','C17 栅极电压  /  V',a,[-12,-8,-4,0,4,8,12,16],[0,1,2,3,4,5],1,1.8),
('vo','U4 后等效负载电压  /  V',a,[-6,-4,-2,0,2,4,6,8,10,12],[0,1,2,3,4,5.1],1,None),
('im','J1 输入电流  /  mA',a,[0,.2,.4,.6,.8,1,1.2,1.4],[0,200,400,600,800],1000,None)],
'前一轮断电时长会改变 C17 与等效负载电容的残压。图中电流含 C16 充电，不能当作 U4 的额定限流。')
render('B_foldback','B    PORT5 启动和保护','B1、B2 的短路电流比例为 54%，B3、B4 为 40%。B4 在 3.8 V 才逐渐带载。',{'B1':'空载','B2':'100 mA 预接','B3':'100 mA 预接','B4':'100 mA 延后'},[
('port','PORT5  /  V',b,[0,10,20,30,40,50,60],[0,1,2,3,4,5.2],1,4.5),
('im','U5 输出电流  /  mA',b,[0,5,10,15,20,25,30,35],[0,50,100,150,200,250],1000,None),
('oc','U9 输入 OC_RC  /  V',b,[0,10,20,30,40,50,60],[0,.5,1,1.5,2,2.5],1,1.8)],
'B3 模拟外设在低压就吸收电流，达到折返限制后无法继续升压。过流门限在本组只作标记，未控制 Hub 关断。')
render('C_fault','C    无电漏电假设与上电联锁','Q2 门极参数为 1.8 V。C4、C5 使用 10 kΩ 上拉，C6 提前放行，C7 改用 4.7 kΩ 假设。',{'C4':'140 µA  ·  120 ms','C5':'160 µA  ·  120 ms','C6':'160 µA  ·  15 ms','C7':'160 µA  ·  120 ms'},[
('raw','共享故障线 RAW_OC_N  /  V',c,[0,20,40,60,80,100,120,140,160],[0,1,2,3,3.5],1,1.8),
('oc','U9 输入 OC_RC  /  V',c,[0,20,40,60,80,100,120,140,160],[0,1,2,3,3.5],1,1.8),
('port','PORT5  /  V',c,[0,20,40,60,80,100,120,140,160],[0,1,2,3,4,5.2],1,4.5)],
'图中漏电值用于搜索联锁条件，未测得 U6 实际漏电。仅此组假设故障会阻止端口开启。')
render('D_overlap','D    外设和蓝牙发射重叠','3 ms 时 C3 负载从 80 mA 升至 262 mA。D3、D11 用 400 µF，D16、D19 用 200 µF。',{'D3':'200 mA  ·  1 ms','D11':'200 mA  ·  2 ms','D16':'200 mA  ·  1 ms','D19':'100 mA  ·  2 ms'},[
('v5','U4 后 V5  /  V',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[4,4.2,4.4,4.6,4.8,5],1,4.5),
('port','U6 输入 PORT5  /  V',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[4,4.2,4.4,4.6,4.8,5],1,4.5),
('v33','U3 近端 V33  /  V',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[3.282,3.285,3.288,3.291,3.294,3.297],1,None)],
'模型中 V33 尚稳定时 PORT5 可能先低于 U6 输入下限。U7 为理想化限流稳压模型，未计算环路带宽与寄生参数。')
render('E_bias','E    采购电容偏压与两口合计负载','四只 1210 合计 185.7 µF，另有 C21 0.1 µF。源端 5 V、0.25 Ω，U3 的 262 mA 平台持续 2 ms。',{'E1':'空载','E2':'合计 50 mA','E3':'合计 100 mA','E4':'合计 200 mA'},[
('v5','U4 后 V5  /  V',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[3.2,3.6,4,4.4,4.8,5.2],1,4.5),
('port','U6 输入 PORT5  /  V',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[3.2,3.6,4,4.4,4.8,5.2],1,4.5),
('im','J1 输入电流  /  mA',c,[2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8],[200,250,300,350,400,450,500],1000,None)],
'电容用常数等效，电流为充放电和负载共同作用的结果。100 mA 是有条件的测试上限，不能用作两口能力承诺。')
print('Rendered five vector waveform sheets from saved HSPICE outputs.')
