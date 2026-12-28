"""A7 true-size decal tracing and local blank tag fitting. Read only original CAD curves."""
from parts import *
from options import icon
from html import escape
from xml.etree import ElementTree
INK='#173e40';MUTED='#4b6568';GREEN='#007766'
def paths(c):
    if c.geom_type!='Polygon':return ''.join(paths(g)for g in c.geoms)
    def ring(r):
        return 'M'+' '.join('%.4f %.4f'%(x,y)for x,y in r.coords[:-1])+'Z'
    return ring(c.exterior)+''.join(ring(l)for l in c.interiors)
def show(c,x,y,f):
    return f'<path transform="translate({x} {y})" fill="{f}" fill-rule="evenodd" d="{paths(c)}"/>'
def label(x,y,t,size=3.05,fill=INK,bold=0,anchor='start'):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(t)}</text>'
def line(x,y,u,v,c='#afc3bf',w=.24):
    return f'<path d="M{x} {y}L{u} {v}" fill="none" stroke="{c}" stroke-width="{w}"/>'
def guide(x,y,w,h):
    s=''
    for sx in (-1,1):
        for sy in (-1,1):
            a=x+sx*w*.5;b=y+sy*h*.5
            s+=line(a,b+sy*.19,a,b+sy*1.12,'#80908d',.115)+line(a+sx*.19,b,a+sx*1.12,b,'#80908d',.115)
    return s
def main():
    sheet=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297" font-family="Microsoft YaHei UI,Microsoft YaHei,SimSun,sans-serif" id="sheet">','<rect width="210" height="297" fill="white"/>']
    emit=sheet.append
    emit(label(12,12,'SG12L    /    LEGENDS     ·     A7',2.68,GREEN,1))
    emit(label(198,12,'拾光   /   L 蓝牙版',3.05,INK,1,'end'))
    emit(label(12,22,'键帽与铭牌  /  实尺描字纸',6.1,INK,1))
    emit(label(12,29,'以打印件的同一组字槽轮廓出图。打印选实际大小 100%，先量右下方校准尺，确认 50 mm 后再裁剪。',2.92,MUTED))
    emit(line(12,33,198,33))
    curves=[[legends(k,i) if k!='other'else icon(i) for i in range(12)]for k in ('pink','mint','other')]
    cink=['#bf4e6c','#a64859','#256c62']
    for j in range(2):
        yy=42+j*70
        emit(label(12,yy,'01    /    彩色字样'if j==0 else'02    /    单色字样',3.5,GREEN,1))
        emit(label(198,yy,'上边朝 USB 进线侧  ·  四角标记框 11 × 11 mm'if j==0 else'每套只用三行四列  ·  K1 左上，K12 右下',2.74,MUTED,0,'end'))
        for g,L in enumerate(curves):
            cx=41+64*g
            emit(label(cx,yy+8.7,['F 功能区','方向数字区','图案数字区'][g],2.88,INK,1,'middle'))
            for i,m in enumerate(L):
                assert m.is_valid and box(-5.5,-5.5,5.5,5.5).contains(m)
                x=cx+14.1*(i%4-1.5);y=yy+19+(i//4)*15.10
                emit(guide(x,y,11,11));emit(show(m,x,y,'#111'if j else cink[g]))
    emit(line(12,176,198,176))
    emit(label(12,185,'03    /    两款原刻字与自填牌面',3.5,GREEN,1))
    emit(label(198,185,'原刻字按中心区取样  ·  自填框 44 × 9 mm',2.74,MUTED,0,'end'))
    for j,k in enumerate(('pink','mint')):
        cx=60+90*j
        m=af.translate(badge_shape(k)-badge_shape('blank'),-47.3,-71)
        assert box(-23.5,-5.8,23.5,5.8).contains(m)
        emit(guide(cx,199,47,11.6));emit(show(m,cx,199,'#296a65'if not j else '#385c7d'))
        emit(guide(cx,217,44,9));emit(f'<text class="name" x="{cx}" y="218.6" font-size="4.6" font-weight="700" text-anchor="middle" fill="{"#23645c" if j==0 else "#ae4862"}">拾光 12L</text>')
    emit(label(105,230,'自填牌面示意。可打开「铭牌与描字纸.html」换成自己的名字，再打印这一页。',2.83,MUTED,0,'middle'))
    emit(line(12,235,198,235))
    for j,t in enumerate([
        '作为填色底稿时，用薄纸按四角标记裁切，居中叠看，薄笔沿凹字逐笔填色。面漆、油墨须先试在余料上。',
        '如要贴字，另选可印刷的薄贴膜，裁到标记内、圆角修边。按键表面有浅弧，小字附近可缩边避免起翘。',
        '自填牌用无字款 badge-blank。试纸放到折角右侧的平面，避开底边双槽和倒角。此纸样不改变实体刻字。',
        '此页只供描画和贴字。组装及试插仍看 A1～A6。改名在本地完成，纸样不会自动上传。']):
        emit(label(12,245+8*j,'%02d'%(j+1),2.92,GREEN,1));emit(label(20,245+8*j,t,2.78))
    emit(line(12,279,198,279));emit(label(12,285,'按 210 × 297 mm 纸张、无页眉页脚和自动缩放打印。',2.62,MUTED))
    emit(line(148,285,198,285,INK,.28))
    for a in range(148,199,10):emit(line(a,283.9,a,286.1,INK,.22))
    emit(label(173,282.98,'50 mm',2.22,MUTED,0,'middle'))
    page='\n'.join(sheet+['</svg>'])
    ElementTree.fromstring(page)
    (HERE/'预览/A7-键帽与铭牌描字纸.svg').write_text(page,encoding='utf-8')
    blank=badge_shape('blank').intersection(box(13.82,63.86,79.10,78.64))
    marker=show(blank,0,0,'currentColor')
    template=(HERE/'源文件/transfer.html.in').read_text('utf-8-sig')
    content=template.replace('[[MARKS]]',marker).replace('[[SHEET]]',page)
    (HERE/'铭牌与描字纸.html').write_text(content,encoding='utf-8')
    print('72 key labels, 2 artwork samples, 2 custom name areas')
if __name__=='__main__':main()
