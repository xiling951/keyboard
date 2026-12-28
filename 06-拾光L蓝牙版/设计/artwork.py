"""Offline visual inspection of actual JLCEDA manufacturing output. No remote viewer."""
from camcheck import CAM,read,digest,pieces,union
from footprints import *
from pathlib import Path
from xml.sax.saxutils import escape
import sys,re,csv,collections,math
sys.path.insert(0,str(ROOT.parent/'07-嘉立创Agent'))
from printdocs import pdf
from review import case,need
def short(n):
    a='%.4f'%n
    return a.rstrip('0').rstrip('.')if abs(n)>.00005 else'0'
def path(o):
    if o.is_empty:return ''
    parts=[]
    for item in pieces(o.simplify(.003,preserve_topology=True)):
        for r in (item.exterior,*item.interiors):
            parts.append('M'+' '.join(short(x)+','+short(y)for x,y in r.coords[:-1])+'z')
    return ''.join(parts)
def key(r):
    stem=r.rstrip('0123456789')
    return (['U','J','TP','TVS','Q','Y','K','E','L','D','C','R','H'].index(stem),int(r[len(stem):]))
def refs(p,app):
    out={}
    for r,s in sorted(p['parts'].items(),key=lambda t:key(t[0])):
        z=s['side']
        matches=[t for t in p['pads']if t['ref']==r]
        geos=[padshape(t) for t in matches]
        rings=[box(*b[2:6])for b in p['bodies']if b[0]==r]
        body=union(rings);extent=union([*geos,*rings])
        if r.startswith('K'):body=box(s['x']-7,s['y']-7,s['x']+7,s['y']+7)
        if body.is_empty:body=extent.envelope
        net=[dict(pin=t['pin'],net=t['net'],x=t['x'],y=t['y'],z=t['z'],land=path(g))for t,g in zip(matches,geos)if t['plated']]
        keypin=1
        flag='普通阻容无极性。'
        if r.startswith('U')or r.startswith(('TVS','Q','Y')):flag='红点指第 1 脚，先看器件圆点或倒角。'
        elif r.startswith('D'):flag='第 1 脚为阴极 K，色环端朝 ROW。'
        elif r.startswith('L'):flag='第 1 脚为 DO，第 3 脚为 DI。以灯珠数据表的缺角和脚序复核。'
        elif r.startswith('TP'):flag='仅为接触焊盘。请按下表接线，避免同时从调试器和 J1 供电。'
        elif r.startswith('H'):flag='非金属安装孔，M2 紧固件。'
        elif r.startswith('K'):flag='轴座装在背面，核对中心孔、两个针脚孔和托板的方向。'
        elif r.startswith('E'):flag='编码器正面插入。D、E 是开关脚，A、C、B 是相位及公共端。'
        elif r in ['J1','J2','J3']:flag={'J1':'只从上沿接主机或 5 V 电源。','J2':'右侧 C 口接低功耗外设，受 U6 控制。','J3':'右侧 A 口接低功耗外设，背装弯脚。'}[r]
        elif r.startswith('J'):flag='板上焊盘，可焊接细线，无需购买插座。'
        x,y=s['x'],s['y']
        if r in ['J1','J2','J3']:x,y=body.centroid.coords[0]
        if r.startswith('H'):x,y=s['x'],s['y']-2.15
        if r.startswith('K'):x,y=s['x']+.1,s['y']-4.4
        if r=='U3':x+=2.7
        if r.startswith('TP'):y-=1.35
        if r=='J4':y-=1.5
        if r in ['J5','J6']:x+=1.45
        first=net[0]if net and r[0:1]not in('R','C')else None
        fs=.76 if s['pkg']in('0603','0805','SOD323','WS2812B-2020-V6')else 1.28 if r.startswith(('K','E'))or r in ('U1','U2','U3','J1','J2','J3')else .83
        angle=90 if (s['rot']%180 and s['pkg']in('0603','0805','1210','SOD323')) or r in('J5','J6')else 0
        out[r]={**s,'pos':[round(x,3),round(y,3),fs,angle],'shape':path(body),'bounds':list(extent.bounds),'pin':net,'flag':flag,'first':[first['x'],first['y']]if first else None,'buy':app.get(r,'')}
    return out
def basepaths(cam):
    platedholes=union(stadium(x,y,w,h)for z,x,y,w,h in cam.holes if z and (w>.302 or h>.302))
    holes=union([cam.npth,platedholes])
    substrate=cam.board.difference(holes)
    return dict(outline=path(cam.board),surface=path(substrate),drilled=path(holes),vias=path(cam.cut.difference(holes)),
                layers=[dict(metal=path(cam.layer['G'+s+'L'].difference(cam.cut)),gold=path(cam.layer['G'+s+'L'].intersection(cam.layer['G'+s+'S']).difference(cam.cut)),
                             silk=path(cam.layer['G'+s+'O']),paste=path(cam.layer['G'+s+'P']))for s in 'TB'])
def svg(result,side,kind):
    bd=result['drawing'];a=bd['layers'][side];w=result['w'];x0=result['x0'];h=result['h']
    side_flip=2*x0+w
    y0=0
    view=' '.join(map(short,[x0-3,-3,w+6,h+6]))
    flip='translate('+short(side_flip)+' 0) scale(-1 1)'if side else ''
    items=['<svg xmlns="http://www.w3.org/2000/svg" width="'+short(w+6)+'mm" height="'+short(h+6)+'mm" viewBox="'+view+'">','<g transform="'+flip+'" fill-rule="evenodd" stroke-linejoin="round">']
    def put(name,col,stroke='none',width='0'):
        items.append(f'<path d="{name}" fill="{col}" stroke="{stroke}" stroke-width="{width}"/>')
    green=result['green'] and kind=='photo'
    put(bd['surface'],'#1c5045'if green else'#f5f5f2','#536c79','.13')
    if kind=='inner':
        put(bd['surface'],'#173640');put(bd['internal'][side],'#8bd1bc');put(bd['vias'],'#143846');items.append('</g></svg>');return ''.join(items)
    if kind=='copper':
        put(bd['surface'],'#184451')
        put(a['metal'],'#91c7c2')
        put(bd['vias'],'#143846')
    elif kind=='photo':
        put(a['metal'],'#246c57'if green else'#e9eeed')
        put(bd['vias'],'#154c42'if green else'#cbdad8')
    put(a['gold'],'#d3a247','#906128','.024')
    if kind=='photo':put(a['silk'],'#fbfffa'if green else'#213c49')
    if kind=='mount':
        if not side:
            for r,t in result['parts'].items():
                if not r.startswith('K'):continue
                x,y=t['x'],t['y']
                items.append(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" fill="none" stroke="#629295" stroke-width=".11" stroke-dasharray="1 .6"/><text x="{x}" y="{y-3.35}" font-size="1.28" text-anchor="middle" fill="#426765" font-family="Consolas,monospace" font-weight="bold">{r}</text>')
        items.append('<g fill-opacity=".85">')
        for r,t in result['parts'].items():
            if t['side']!=side or r.startswith('H'):continue
            put(t['shape'],'#d8ebed','#386668','.075')
        items.append('</g>')
        for r,t in result['parts'].items():
            if t['side']!=side:continue
            if t['first']:
                x,y=t['first'];items.append(f'<circle cx="{x}" cy="{y}" r=".205" fill="#c42a2a" stroke="white" stroke-width=".05"/>')
            x,y,sz,ang=t['pos']
            mirror='scale(-1 1)'if side else ''
            items.append(f'<text transform="translate({x} {y}) {mirror} rotate({ang})" x="0" y="{round(sz*.32,3)}" text-anchor="middle" font-family="Consolas,monospace" font-size="{sz}" fill="#0b344a" stroke="#fff" paint-order="stroke" stroke-width=".15" font-weight="bold">{r}</text>')
    items.append('</g></svg>')
    return ''.join(items)
def draw(n):
    v,work,design=case(n);q=work/'reopen'
    need(OUT==design,'Variant mismatch')
    cam=CAM(n,True);cam.layers();need(not cam.errors,'bad CAM')
    layout=cam.s;mapping={}
    lines=list(csv.DictReader((ROOT/'采购/36项选型复核.csv').open(encoding='utf-8-sig')))
    for line in lines:
        for r in re.split(r'[、,， ]+',line[v+'板上位号']):
            match=re.fullmatch(r'([A-Z]+)(\d+)[~–-](?:[A-Z]+)?(\d+)',r)
            for k in [match[1]+str(i)for i in range(int(match[2]),int(match[3])+1)]if match else [r]:
                if k in layout['parts']:mapping[k]=line['编号']+' · '+line['商品编号']+' · '+line['订货料号']
    need(len(mapping)==(145 if v=='C'else 139),'BOM did not match all installed parts '+str(set(layout['parts'])-set(mapping)))
    a,b,g,h=cam.board.bounds
    record=dict(id=n,v=v,w=round(g-a,3),h=round(h-b,3),x0=round(a,3),parts=refs(layout,mapping),drawing=basepaths(cam),tracks=layout['tracks'],vias=layout['vias'],rf=layout['rf'],sha256=digest(cam.d/'Gerber.zip'))
    record['green']=bool(cam.inner and v=='S')
    record['ncopper']=cam.n_layers
    if cam.inner:
        record['drawing']['internal']=[path(cam.layer[t].difference(cam.cut))for t in cam.inner]
        design=design/'四层'
    images=design/'制板图';images.mkdir(parents=True,exist_ok=True)
    for i,side in enumerate(['正面','背面']):
        if cam.inner:(images/('内地'+str(i+1)+'.svg')).write_text(svg(record,i,'inner'),encoding='utf8')
        for k,label in [('photo','裸板'),('mount','装配'),('copper','铜层')]:
            src=svg(record,i,k)
            (images/(side+label+'.svg')).write_text(src,encoding='utf8')
    template=Path(__file__).with_name('board-view.html.in').read_text(encoding='utf8')
    if cam.inner:template=template.replace('../../工程入口.html','../../../工程入口.html')
    view=template.replace('__RECORD__',json.dumps(record,separators=(',',':'),ensure_ascii=False).replace('</','<\\/'))
    (design/'交互查板.html').write_text(view,encoding='utf8')
    print(v,len(record['parts']),len(mapping),len(view))
    return record
if __name__=='__main__':draw(sys.argv[1])
