"""A3 annotated placement atlas from actual checked outer artwork and design records."""
from pathlib import Path
import csv,sys,os,re,math,json,html,itertools,hashlib
from printdocs import pdf
import pymupdf
from review import ROOT,need,load
from publish import check_local
def esc(x):return html.escape(str(x))
def key(r):
    m=re.fullmatch('([A-Z]+)([0-9]+)',r)
    if not m:raise ValueError(r)
    return m[1],int(m[2])
CSS='''
@page{size:420mm 297mm;margin:0}
*{box-sizing:border-box}body{margin:0;background:#e9eeef;color:#163546;font:11pt/1.55 "Microsoft YaHei","Noto Sans CJK SC",sans-serif;-webkit-print-color-adjust:exact}
section{background:white;position:relative;width:420mm;height:296.6mm;margin:auto;padding:11mm 13mm;break-after:page}
section:last-of-type{break-after:auto}header,footer{display:flex;align-items:center;justify-content:space-between}
header{height:23mm;border-bottom:.55mm solid #173648}h1{font-size:21pt;margin:0}small{font:700 11pt Consolas;color:#06645e;display:block;letter-spacing:1.3px}
.tag{font:700 14pt Consolas;color:#9b4d3d;background:#fbefea;border-radius:2.5mm;padding:2mm 5mm}
main{display:grid;grid-template-columns:305mm 82mm;gap:7mm;height:239mm;align-items:center}
main svg{width:100%;height:233mm;display:block}
aside{padding:4mm 4.4mm 2mm;background:#f2f7f7;border-radius:3mm;font-size:11.3pt}aside p{margin:1.3mm 0 4mm}
h2{font-size:13pt;padding:0;color:#05655c;margin:0}.edge{color:#8c402f;font-weight:700}
section.detail main{grid-template-columns:251mm 136mm}
footer{height:11mm;border-top:.35mm solid #98b2b8;font-size:10pt;color:#395767}
.b{color:#a54134}.t{color:#126055}.mono{font:10pt Consolas,"Microsoft YaHei";font-weight:600}table{border-collapse:collapse;width:100%;font-size:9.4pt}
th,td{text-align:left;white-space:nowrap;padding:0 .9mm;height:5.31mm;line-height:1}
th{background:#154354;color:white;font-weight:500;height:7mm}tr:nth-child(odd){background:#ecf3f4}
tr td:first-child{font-weight:700}td:nth-last-child(-n+3),th:nth-last-child(-n+3){text-align:right}
.table{height:239mm;padding:5mm 0;display:grid;grid-template-columns:repeat(4,1fr);gap:4mm;align-items:start}
.dim{color:#837358}a{color:inherit;text-decoration:none}.detail table{font:10.2pt Consolas,"Microsoft YaHei"} .detail aside{background:#f1f6f6}
footer .neighbor{display:none}
@media print{footer a{display:none}footer .neighbor{display:inline}}
@media screen{section{margin-bottom:8mm;box-shadow:0 2mm 6mm #c9d2d3}}
'''
def block(h,p):return '<h2>'+h+'</h2><p>'+p+'</p>'
def compact(s):
    return s.replace('MX hotswap CPG151101S11-2','CPG151101S11-2').replace('ESP32-C3-WROOM-02-N4','C3-WROOM-02-N4')
def build(v):
    files=[]
    for version in ('R5','G4'):
        n='SG12L-'+('S-'if v=='S'else'')+'project'+version
        check_local(n)
        files.append(load(ROOT/'核验'/v/'native'/n/'reopen/publication.json')['gerber_sha256'])
    folder=ROOT/'电路'/v
    layout=load(folder/'layout.json')
    parts=layout['parts'];labels=sorted(parts,key=key);unplaced=load(ROOT/'核验'/v/'silk.json')['unplaced']
    projs='C 整板'if v=='C'else'S 省板版'
    first='<b class="edge">红点</b> 指首个电气焊盘。芯片为 1 脚，编码器为 A 脚，连接器以厂图脚号为准。'
    special='12 颗轴座均在背面。每个键均保留两侧定位孔。'if v=='C'else'左列 K1、K5、K9 和三颗灯固定在壳内载架。使用 J5、J6 接线，参看结构图 A3 和 A6。'
    svg=[(folder/'制板图'/(side+'装配.svg')).read_text(encoding='utf8')for side in ['正面','背面']]
    for s in range(2):
        need(svg[s]==(folder/'四层/制板图'/(['正面','背面'][s]+'装配.svg')).read_text(encoding='utf8'),'Mount artwork differs. Review variants individually.')
        displayed=re.findall(r'>([A-Z]+\d+)</text>',svg[s])
        need(sorted(k for k,x in parts.items()if x['side']==s and k not in displayed)==[],'Missing ref '+str([k for k,x in parts.items()if x['side']==s and k not in displayed]))
    h=[f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>拾光 L12 · {projs} · 贴装定位</title><style>{CSS}</style><body>']
    def page(i,title,note,body,foot,typ=''):
        h.append(f'''<section class="{typ}"><header><div><small>SHIGUANG L12　/　{v}　 ·　 R5 + G4　 /　 ASSEMBLY　 0{i} of 05</small>
        <h1>{title}　<span style="font-size:13pt;color:#476774">{note}</span></h1></div><div class="tag">{projs}　 0{i}</div></header>
        {body}<footer><span>{foot}</span><span>装配参考　·　非实尺　·　<a href="交互查板.html">打开本地交互查板</a><span class="neighbor">同目录见 交互查板.html</span></span></footer></section>''')
    def art(s,detail=False):
        diagram=svg[s]
        if detail:
            x=74 if s==0 else 2*(0 if v=='C'else 22.5)+(125.7 if v=='C'else 99.9)-128
            diagram=re.sub(r'viewBox="[^"]+"',f'viewBox="{x} -1 54 54"',diagram,count=1)
        return diagram
    for s in range(2):
        count=sum(b['side']==s for b in parts.values())
        body=block('图面方向','键帽朝上，J1 在上边，J2 与 J3 的接口朝右。虚线方框指示轴心所在。' if not s else '沿左右方向翻转板子，J1 仍在上边，J2 与 J3 的接口朝左。图已镜像，勿再次翻转。')
        body+=block('这面怎么装',
                ('先贴阻容、U4、U5 及底部带散热焊盘的 U6。检查底部是否桥连。待另一面贴完并清洁后再装编码器。'if not s else '先核 U1 倒角、U2 圆点和 U3 天线端。背装 J1、J2、J3，核对插入方向和外壳脚后再焊。')+special)
        body+=block('极性与方向',first+' 灯珠按 WS2812B-2020-V6，脚 1 是 DO，脚 3 是 DI。二极管色环在 1 脚阴极。')
        body+=block('图上有、板上可能没有',f'本面有 {count} 个位号，含孔位和接线盘。两面合计 {len(unplaced)} 个位号未在实体丝印排下，见第 5 页标记。装配图保留全部设计位号。')
        body+=block('合壳前','先空载测电源。测试 J1、J2 的两种插向及 J3。检查 U3 天线与壳体、螺丝、导线的距离。')
        page(s+1,['正面装配','背面装配'][s],['键帽面 · 从正面看','焊接面 · 从背面看'][s],'<main>'+art(s)+'<aside>'+body+'</aside></main>','淡蓝为器件占位，金色为焊接区。绘图来自复核后的外层光绘与器件坐标。图中外形用于辨位。')
    for s in range(2):
        picks=['U4','Q1','U5','U6','R11','R13','R14','R12','R31','R32','C16','C17','C19','C20','C32','C33']if not s else ['U1','U2','U3','U7','U8','U9','Q2','Y1','J1','J2','J3','TVS1','TVS2','TVS3','TP1','TP2','TP5']
        picks=[k for k in picks if parts[k]['side']==s]
        def dt(k):
            b=parts[k]
            return f'<tr><td>{k}</td><td>{esc(compact(b["value"]))}</td><td>{b["x"]:.2f}</td><td>{b["y"]:.2f}</td><td>{b["rot"]}°</td></tr>'
        table='<table><tr><th>位号</th><th>设计值</th><th>X</th><th>Y</th><th>角度</th></tr>'+''.join(dt(k)for k in picks)+'</table>'
        if s==0:
            note=block('U4 / U5 有不同的限流值','两颗均为低有效 CH217A。U4 配 R11 120 kΩ，U5 配 R13 249 kΩ。U6 为 TPS25821DSSR，中心焊盘接地，IREF 配 100 kΩ、0.5%。')
            note+=block('先测正常上电，再做快重插','先留空下游。测 VBUS、V5、V33、H33，再看端口电源 PORT5、故障和告警。J2 空口时不要预期 VBUS 已经打开。')
        else:
            note=block('控制器和集线器不能换封装','U1 为 LQFP48。U2 用 CH334U 的 QSOP28 外形，Y1 为 12 MHz。U3 天线端朝板内凹口，图外仍有模块和调试触点，见第 2 页全图。')
            note+=block('上行与两路下行','J1 是主机与电源入口。J2 是下行 C 口，J3 是下行 A 口，只供低功耗外设。上下游均核对 GND、VBUS、D+、D− 后才可接线。')
        note+=table+'<p>表内 X、Y 均以正视设计坐标计。连接器原点在板边，实际焊脚在板内。</p>'
        page(s+3,['电源区放大','主控区放大'][s],['正面 · 上端与右侧','背面 · 上端与左侧'][s],'<main>'+art(s,True)+'<aside>'+note+'</aside></main>','图中只截取控制器区域。跨出边界的器件，请连同整板图与原理图核对。','detail')
    def row(k):
        b=parts[k];side='背'if b['side']else'正'
        u=esc(compact(b['value']));symbol='*' if k in unplaced else ''
        return f'''<tr><td class="{'b'if b['side']else't'}">{k}{symbol}</td><td>{side}</td><td>{u}</td><td>{b['x']:.2f}</td><td>{b['y']:.2f}</td><td>{b['rot']}°</td></tr>'''
    top='<table><tr><th>位号</th><th>面</th><th>设计值</th><th>X</th><th>Y</th><th>转角</th></tr>'
    n=math.ceil(len(labels)/4)
    table='<div class="table">'+''.join(top+''.join(row(k)for k in labels[t:t+n])+'</table>' for t in range(0,len(labels),n))+'</div>'
    page(5,'按位号找器件',f'共 {len(labels)} 个标识 · 星号表示本体丝印未排下该位号 · 设计坐标 mm',table,'从 C 整板正面左上向右为 X、向下为 Y。S 沿用同一坐标系。角度为封装放置记录，背装含翻面，勿直接用于贴片机。')
    src=folder/'贴装定位.html';dest=folder/'贴装定位.pdf'
    src.write_text(''.join(h)+'</body></html>',encoding='utf8')
    pdf(src,dest)
    with pymupdf.open(dest)as book:
        need(len(book)==5,'A3 page count '+str(len(book)))
        need(all(n in book[4].get_text() for n in labels),'Ref index text')
        need(all(abs(p.rect.width-1191)<3 and abs(p.rect.height-842)<3 and len(p.get_text())>200 for p in book),'A3 size or content')
        for pg in book:
            need(not pg.get_links() and '交互查板.html' in pg.get_text(),'Printed copy must be portable')
            outside=[r[:5]for r in pg.get_text('words') if r[2]>pg.rect.width-9 or r[3]>pg.rect.height-10]
            need(not outside,str(outside[:4]))
    print(v,len(labels),'references',len(unplaced),'unprinted',dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest()[:16])
if __name__=='__main__':
    for v in sys.argv[1:]or 'CS':build(v)
