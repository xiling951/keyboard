"""Print one fold-over connection card and one matching key guide per A4, driven by the shipping VIA layout."""
import csv,html,re,tempfile
from pathlib import Path
import pymupdf
from printdocs import pdf
from review import ROOT,TMP,need,load
STYLES="""@page{size:A4;margin:0}
*{box-sizing:border-box}html,body,h1,h2,h3,p{margin:0}body{font-family:Arial,"Microsoft YaHei",sans-serif;color:#193932}
article{width:210mm;height:296.85mm;break-after:page;padding:10.3mm 12mm;--ink:#99445a;--pale:#fbeef0;--mid:#e3a8b8;--bdr:#ebcbd5}
article:last-child{break-after:auto;--ink:#126661;--pale:#e6f5f3;--mid:#68b4ad;--bdr:#b7dad7}
header,footer,.top,.label,.line,aside{display:flex;align-items:center;justify-content:space-between}
header,footer{height:9.5mm;color:#526965;font-size:8pt}
main{display:grid;grid-template-columns:1fr 1fr;height:126mm;outline:.18mm solid #9aa8a3;position:relative}
main+main{margin-top:5mm}
main:after{content:'';position:absolute;left:50%;top:0;bottom:0;border-left:.22mm dashed #839691}
section{width:93mm;height:126mm;padding:6.3mm;position:relative}
.top{color:var(--ink);font-size:7.6pt;letter-spacing:.32mm;font-weight:bold}
.top span{letter-spacing:.1mm;font-weight:400;color:#4c655f}
h1{font-size:24pt;line-height:1.24;letter-spacing:1mm}
h2{font-size:13.4pt;line-height:1.2;margin:2.2mm 0 3.1mm;letter-spacing:.45mm}
h3{font-size:9.6pt;margin:2.9mm 0 1mm;line-height:1.3;color:var(--ink)}main+main h3{margin-top:1.8mm;margin-bottom:.8mm}main+main h2{margin-bottom:2mm}
p{font-size:8.35pt;line-height:1.56}
b{font-weight:700}em{font-style:normal;color:var(--ink);font-weight:bold}
.small{font-size:7.8pt;line-height:1.56;color:#425e59}
aside{background:var(--pale);padding:2.8mm 3mm;border-radius:2.2mm;gap:3.2mm}
aside svg{width:21mm;flex-shrink:0}
aside div{flex:1;font-size:8pt;line-height:1.7}
aside div b{display:inline-block;min-width:11mm;color:var(--ink)}
.cut{position:absolute;left:6.3mm;right:6.3mm;bottom:5.5mm;border-top:.23mm solid var(--bdr);padding-top:2.1mm}
.cover{background:var(--pale);text-align:center}
.cover img{display:block;background:white;object-fit:contain;width:73mm;height:54mm;border-radius:3.1mm;margin:5mm auto 4.2mm}
.cover p{color:var(--ink);letter-spacing:.85mm;margin:2mm 0 4mm;font-size:8.7pt}
.line{gap:3mm;justify-content:flex-start;margin-top:3mm;font-size:8.1pt;color:#465d58}
.line i{border-bottom:.17mm solid var(--mid);flex:1;height:3mm}
.line i:last-child{max-width:19mm}
.label{font-size:8pt;color:var(--ink);margin:2mm 0 .9mm;line-height:1.2}
.label span{color:#4c635c;font-size:7.2pt}
.keys{display:grid;grid-template-columns:repeat(4,1fr);gap:.72mm 1mm}
.keys span{border-radius:1.25mm;line-height:5.25mm;text-align:center;color:#173c39;font-size:8pt;background:var(--pale);border-bottom:.26mm solid var(--bdr)}
table{border-collapse:collapse;width:100%;font-size:8.4pt;text-align:center}
th,td{padding:.75mm 0;line-height:1.2;width:27%;border-bottom:.21mm solid var(--bdr)}
th{color:var(--ink);background:var(--pale);font-size:8pt}
th:first-child{width:16%;color:var(--ink)}
.foot{font-size:7.5pt;line-height:1.52;color:#3f5852}
"""
def records():
    folder=ROOT/'固件/VIA'
    with (folder/'四层键位.csv').open(encoding='utf-8-sig',newline='')as f:
        data=list(csv.reader(f))[1:]
    layout=load(folder/'Factory.layout.json')
    need(len(data)==96,'VIA entries')
    keys=[]
    for i,row in enumerate(data):
        layer,k=divmod(i,24)
        if k==0:keys.append([])
        j,m=divmod(k-12,3)
        ref='K'+str(k+1) if k<12 else 'E'+str(j+1)
        action='按下'if k<12 else ['逆时针','按下','顺时针'][m]
        code=(layout['layers'][layer][k] if k<12 else layout['layers'][layer][12+j] if m==1 else layout['encoders'][j][layer][m//2])
        need((row[0],row[1],row[4],row[5])==('L'+str(layer),ref,action,code),str(i)+' layout')
        keys[-1].append(re.sub(r'^M\d+\s+','',row[6]).replace('播放 / 暂停','播放暂停').replace('回到 L0','回 L0'))
    need(keys[0][12:]==keys[1][12:] and keys[2][19]=='小数点' and keys[2][22]=='Enter' and layout['layers'][3][11]=='LCTL(LALT(KC_J))','Key guide')
    return keys
def matrix(keys):
    headings=[('文字编辑','首次启动'),('功能键','樱花粉键帽'),('数字键','薄荷蓝键帽'),('常用快捷键','Windows')]
    return ''.join(f'<div class="label"><b>L{i}　{name}</b><span>{desc}</span></div><div class="keys">'+''.join('<span>'+html.escape(k)+'</span>'for k in keys[i][:12])+'</div>' for i,(name,desc)in enumerate(headings))
def dials(layer):
    body='<table><tr><th>编号</th><th>左转</th><th>按下</th><th>右转</th></tr>'
    for i in range(4):
        data=layer[12+i*3:15+i*3]
        body+=f'<tr><th>E{i+1}</th>'+''.join('<td>'+html.escape(k)+'</td>' for k in data)+'</tr>'
    return body+'</table>'
def wheel():
    svg='<svg viewBox="0 0 110 84" xmlns="http://www.w3.org/2000/svg"><g fill="#fff" stroke="var(--mid)" stroke-width="1.2">'
    for i in range(12):
        svg+=f'<rect x="{2+i%4*15}" y="{5+i//4*16}" rx="2.5" width="12" height="13"/>'
    circles=[(74,13,10),(98,13,10),(86,39,14),(86,68,15)]
    for x,y,r in circles:svg+=f'<circle cx="{x}" cy="{y}" r="{r}"/>'
    svg+='</g><g fill="var(--ink)" text-anchor="middle" font-size="10" font-weight="700">'
    for i,(x,y,r) in enumerate(circles):svg+=f'<text x="{x}" y="{y+3.5}">E{i+1}</text>'
    return svg+'</g></svg>'
def page(name,picture,keys):
    image=ROOT/'结构/预览'/picture
    need(image.is_file(),picture)
    return f"""<article>
    <header><b>拾光 L12　/　{name}</b><span>实物验收后，选配色单面打印一页。沿实线裁成两张，虚线对折，图文朝外。</span></header>
    <main><section>
    <div class="top">01　开始使用<span>SHIGUANG L12</span></div>
    <h2>先接好顶边的 USB-C</h2>
    <aside>{wheel()}<div><b>有线</b> 数据线接电脑，等约 2 秒。<br><b>蓝牙</b> 也要从顶边接 5 V 供电。本机无电池，可能显示 0%。</div></aside>
    <h3>切换连接　E1 ＋ E4</h3>
    <p>先按 E1，在 0.15 秒内按下 E4，同时按稳 1.1 秒再松手。提示灯绿为有线，蓝为蓝牙。切回有线前先接好电脑。</p>
    <h3>第一次配对</h3>
    <p>进入蓝牙后，两分钟内在手机或电脑上选择 <b>Shiguang L12</b>。一次只连接一台。</p>
    <h3>改配新设备</h3>
    <p>先断开原设备蓝牙，再拔电。按住四只旋钮接电，启动后再保持至少 6 秒。看到紫灯后松手，在两分钟内配对。关闭灯效时按时长判断。</p>
    <div class="cut foot">右侧两口仅接已验证的低功耗外设，不能充电。扩展设备需有线连接电脑，蓝牙只传本机按键和旋钮。</div>
    </section>
    <section class="cover">
    <div class="top">SHIGUANG<span>{name}　/　12 + 4</span></div>
    <img src="{image.as_uri()}" alt="拾光键盘效果图">
    <h1>拾光 L12</h1><p>十二颗键，四只旋钮</p>
    <div class="line">送给<i></i>日期<i></i></div>
    <div class="line">来自<i style="max-width:none"></i></div>
    <div class="cut small">把常用的动作，放到手边。</div>
    </section></main>
    <main><section>
    <div class="top">03　四层键位<span>面对键盘，按行对照</span></div>
    {matrix(keys)}
    <div class="cut foot">L0 上的回 L0 键按下后维持本层。L3 心形键发送 Ctrl + Alt + J，需要在电脑上绑定相应操作。</div>
    </section><section>
    <div class="top">02　旋钮速查<span>出厂布局　/　VIA</span></div>
    <h2>换层　E2 ＋ E3</h2>
    <p>同时按稳 1.1 秒再松手，在 L0 至 L3 间循环。四颗灯依次对应四层，断电后记住上次选择。</p>
    <h3>文字和功能键　L0 · L1</h3>
    {dials(keys[0])}
    <h3>数字键　L2</h3>
    <p>转动同上。按 E3 输小数点，按 E4 回车。</p>
    <h3>常用快捷键　L3</h3>
    {dials(keys[3])}
    <div class="cut foot"><em>组合键要快。</em> 两钮间隔不超过 0.15 秒。E4 在文字和功能层单按会删除，切换连接时请先按 E1。</div>
    </section></main>
    <footer><span>A4　/　100%　/　折后 93 × 126 mm</span><span>上下两张可以分别留在盒中和桌面，空白背面可写寄语。</span></footer>
    </article>"""
def build():
    keys=records()
    themes=[('樱花粉','01-樱花粉·键帽与旋钮.png'),('薄荷蓝','02-薄荷蓝·俯视.png')]
    src='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>拾光 L12 随盒使用卡</title><style>'+STYLES+'</style>'+''.join(page(*theme,keys)for theme in themes)+'</html>'
    TMP.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP)as dirname:
        work=Path(dirname)
        (work/'card.html').write_text(src,encoding='utf8')
        pdf(work/'card.html',work/'card.pdf')
        with pymupdf.open(work/'card.pdf')as doc:
            need(len(doc)==2,'A4 pages '+str(len(doc)))
            for index,pg in enumerate(doc):
                size=pg.rect
                need(abs(size.width*25.4/72-210)<.5 and abs(size.height*25.4/72-297)<.5,'A4 size')
                text=pg.get_text()
                need(not pg.get_links()and pg.get_images() and all(q in text for q in ('Shiguang L12',themes[index][0],'F12','Delete','0.15','1.1','回车','日期','寄语')),'Card inspection '+str(index))
                dial_blocks=[b for b in pg.get_text('blocks') if b[0]>size.width*.5 and b[1]>size.height*.79 and '组合键'not in b[4] and b[3]<size.height*.89]
                need(dial_blocks and max(b[3] for b in dial_blocks)*25.4/72<259,'Dial table touches footnote')
                print(themes[index][0],len(text),'characters',len(pg.get_images()),'images')
            doc.set_metadata(dict(title='拾光 L12 · 随盒使用卡',subject='连接、配对与四层出厂键位。两种配色任选一页。',author='SG12L'))
            output=ROOT/'随盒使用卡.pdf'
            dest=work/'release.pdf'
            doc.save(dest,garbage=4,deflate=True)
            dest.replace(output)
if __name__=='__main__':build()
