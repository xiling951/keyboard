"""Convert shared virtual lead paths into single-pass conductors and insulated T splices."""
from pathlib import Path
import csv,json,math
from itertools import combinations
HERE=Path(__file__).resolve().parent.parent/'核验'
def length(q):
    return sum(math.dist(a,b)for a,b in zip(q,q[1:]))
def separation(pt,a,b):
    f=sum((x-y)*(z-y)for x,y,z in zip(pt,a,b))/(math.dist(a,b)**2)
    f=max(0,min(1,f))
    return math.dist(pt,[y+f*(z-y) for y,z in zip(a,b)])
def main():
    rows=list(csv.DictReader((HERE/'S版手焊路径.csv').open(encoding='utf-8-sig')))
    assert len(rows)==16
    for r in rows:
        r['q']=json.loads(r['正视基准 X Y Z 折线 mm'])
    out=[];tees={}
    def add(n,a,b,q,tag):
        ll=length(q)
        # Leave a longer free end for manual access before trimming each short tail.
        cut=max(20,math.ceil(ll*1.12+6)) if tag=='单根短尾' else math.ceil(ll*1.12+6)
        out.append([n,a,b,tag,round(ll,2),cut,json.dumps(q)])
    for x,y in [(x,y)for x in rows for y in rows if x['端二']==y['端一']]:
        n=x['网名'];assert n==y['网名']
        j=x['端二'];q=x['q'][-2:];assert q==y['q'][1::-1]
        t='T-'+j
        tees[j]=(n,t,q[0],min(float(r['至其他结构 mm']) for r in (x,y)))
        add(n,j,t,q[::-1],'单根短尾')
    assert len(tees)==6
    for r in rows:
        a,b=r['端一'],r['端二']
        q=r['q'][int(a in tees):len(r['q'])-int(b in tees)]
        add(r['网名'],('T-'if a in tees else '')+a,('T-'if b in tees else '')+b,q,'主线' if a in tees or b in tees else '直连')
    assert len(out)==22
    dtot=sum(length(json.loads(r[6])) for r in out)
    assert abs(dtot+sum(length(json.loads(r[6])) for r in out[:6])-sum(length(r['q']) for r in rows))<1e-5
    ncuts=sum(r[5]for r in out)
    assert ncuts==754
    tip=.45;rad=.27
    point=[]
    for j,(n,t,p,edge) in tees.items():
        d,near=min((separation(p,a,b),r['网名']) for r in rows if r['网名']!=n for a,b in zip(r['q'],r['q'][1:]))
        gap=d-tip-rad
        other=min(math.dist(p,w)-2*tip for m,_,w,_ in tees.values() if m!=n)
        # Lower bound derived from whole-wire checks, allow 2 µm for CSV roundoff.
        body=edge+rad-tip-.002
        assert min(gap,other,body)>.09
        point.append([t,n,*p,near,round(gap,3),round(other,3),round(body,3)])
    for name,table,data in [
        ('S版分支裁线',['网名','起点','终点','类型','路径 mm','初裁 mm','正视基准 X Y Z 折线 mm'],out),
        ('S版分支余量',['分支节点','网名','X','Y','Z','最近异网线','至异网线 mm','至异网节点 mm','沿关联线至非接点结构下限 mm'],point)]:
        with (HERE/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.writer(f);w.writerow(table);w.writerows(data)
    message=f'''S 版  /  共列与灯的电源分支
16 条接线关系，26 个端子。两段路径各自接到共同焊点时有六处重合，模拟线束中表现为一根线。
实际按 A6 裁 16 段主线或直连线和 6 段短尾，共 22 段，导体路径去重合计 {dtot:.1f} mm，初裁合计 {ncuts} mm。
短尾初裁 20 mm 便于抓取和过孔，安装后留出转弯量，再按实际尺寸修剪。
按线外径 Ø0.54、六处分支接头含绝缘直径 Ø0.90 的局部球形包络，计算值如下。
分支到其他网线的最小空隙 {min(r[6]for r in point):.3f} mm，到其他网分支球的最小空隙 {min(r[7]for r in point):.3f} mm。
沿相关线段到非接点结构的保守下限 {min(r[8]for r in point):.3f} mm，以整段最小值扣除膨大半径和 0.002 回读余量。
原走线的跨网线线、线结构间隙仍见 S版走线检查.txt。分支位于载架背后，三颗灯的电极小窗每脚只穿一根线。
不含剥皮、导体弯折半径、焊料实际形状、沿线延伸的接头或热缩管厚度。若焊接和绝缘后超出包络，须另行试摆和复核。
'''
    (HERE/'S版分支说明.txt').write_text(message,encoding='utf-8-sig')
    print(message)
    page(out,ncuts)

def page(out,ncuts):
    from html import escape
    art=HERE.parent/'预览'
    color={'COL0':'#2157a0','SW1':'#955118','SW5':'#b47520','SW9':'#9a4369','GND':'#163036','V5':'#dc3930','DI9':'#019280','DI5':'#019280','DI1':'#019280','DI13':'#77399b'}
    ink='#153f40';muted='#476767';green='#007766'
    q=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297" font-family="Microsoft YaHei UI,Microsoft YaHei,SimSun,sans-serif">','<rect width="210" height="297" fill="white"/>']
    def text(x,y,v,h=3.1,c=ink,b=0,a='start'):
        q.append(f'<text x="{x}" y="{y}" font-size="{h}" fill="{c}" text-anchor="{a}" font-weight="{700 if b else 400}">{escape(str(v))}</text>')
    def box(x,y,w,h,r=0,fill='#f2f6f4',edge='none'):
        q.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{edge}" stroke-width="0.25"/>')
    def line(x,y,x2,y2,w=.25,c='#b2c6be'):
        q.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{w}"/>')
    def dot(x,y,c):
        q.append(f'<circle cx="{x}" cy="{y}" r="1.28" fill="{c}"/>')
    text(12,12,'SG12L    /    ASSEMBLY     ·     A6',2.68,green,1)
    text(198,12,'拾光   /   L 蓝牙版',3.05,ink,1,'end')
    text(12,22,'S 版分支裁线  /  每脚一根线',6.1,ink,1)
    text(12,29,'配合 A3 核对背面位置。以下按网络画连接关系，位置不按比例。空心圆框指端子，实心点指载架背后的并线点。',2.92,muted)
    line(12,33,198,33)
    text(12,41,'三条共线',3.8,green,1)
    text(198,41,'数字为建议初裁长度，单位 mm。短尾留长，焊后修剪。',2.85,muted,0,'end')
    for j,n in enumerate(['V5','GND','COL0']):
        c=color[n];y=56+j*34
        box(12,y-10,186,31,2.1)
        rs=[r for r in out if r[0]==n and r[3]=='主线']
        tails={r[2]:r for r in out if r[0]==n and r[3]=='单根短尾'}
        assert len(rs)==3 and len(tails)==2
        label=[rs[0][1],*[r[2] for r in rs]]
        text(16,y+1.45,n,3.6,c,1)
        text(16,y+10.6,{'V5':'灯电源','GND':'灯地线','COL0':'按键列线'}[n],2.73,muted)
        xs=[47,91,135,179]
        line(xs[0],y,xs[3],y,.77,c)
        for i,(x,l) in enumerate(zip(xs,label)):
            if i<3:text(x+22,y-1.85,rs[i][5],3.1,c,1,'middle')
            if l.startswith('T-'):
                dot(x,y,c);text(x,y-4.3,l,2.8,c,1,'middle')
                line(x,y,x,y+11,.77,c)
                text(x+3,y+6.3,tails[l][5],2.8,c,1)
                v=tails[l][1];t=y+13
            else:v=l;t=y
            box(x-10,t-3.6,20,7.2,3.6,'white',c)
            text(x,t+1.12,v,3.15,c,1,'middle')
    text(12,158,'七条独立线',3.8,green,1)
    text(198,158,'按键两端导通即可。灯的数据方向按箭头核对。',2.85,muted,0,'end')
    for k,items in enumerate([['SW1','SW5','SW9'],['DI9','DI5','DI1','DI13']]):
        x=12+96*k
        box(x,163,90,8,1,'#e3efeb')
        for xx,t in [(4,'网络'),(27,'起点'),(54,'终点'),(75,'初裁')]:text(x+xx,168.4,t,2.93,green,1)
        for i,n in enumerate(items):
            c=color[n];y=177.7+i*9.2
            r=next(r for r in out if r[0]==n)
            box(x+4,y-3.28,3.25,3.25,.5,'white',c)
            text(x+9.3,y,n,3.05,c,1);text(x+27,y,r[1]);text(x+44,y,'→'if k else '↔',3.2,c,1);text(x+54,y,r[2])
            text(x+78.5,y,r[5],3.1,ink,1,'middle')
            line(x,y+2.35,x+90,y+2.35)
        if k==0:text(x+3,205.2,'三条共线共 15 段，加 7 条独立线，共 22 段。',2.85,muted)
    box(12,214,186,11.2,1.6,'#e3efeb')
    text(16,221.3,f'初裁共 {ncuts} mm   /   建议备 1 m',3.44,green,1)
    text(194,221.1,'只按 A6 裁 22 段，A3 用于核对接点。',2.84,ink,0,'end')
    for j,t in enumerate([
        '三灯先在载架外焊线。每脚单独穿 1 根外径不超过 0.54 的细线，相邻焊点保留绝缘。短尾先留 20 便于夹持。',
        '把灯和轴座放稳，再将短尾接入同色主线。T 点仅是接线位置。不同网络即使交叉也不能焊在一起。',
        '短尾直线净长约 3.9～4.8。弯折、去皮和焊接需另留余量，接线处避开柱顶。热源和助焊残液远离打印件。',
        '接头按含绝缘 Ø0.90 的球估算，最近异网线距约 0.33。接头太长或包覆后偏粗时，移位并试盖确认。',
        '断电逐根核对导通。检查 V5 与 GND 无短接，复查 L9、L5、L1 方向。通电测试三键、三灯和后续灯链。']):
        text(12,235+j*7.62,'%02d'%(j+1),2.97,green,1)
        text(20,235+j*7.62,t,2.83)
    line(12,279,198,279);text(12,285,'正视坐标及间距见核验目录的 S 版分支裁线和余量表。',2.62,muted)
    line(148,285,198,285,.28,ink)
    for xx in range(148,199,10):line(xx,283.9,xx,286.1,.22,ink)
    text(173,282.98,'50 mm',2.22,muted,0,'middle')
    (art/'A6-S版分支裁线.svg').write_text('\n'.join(q+['</svg>']),encoding='utf-8')
if __name__=='__main__':main()
