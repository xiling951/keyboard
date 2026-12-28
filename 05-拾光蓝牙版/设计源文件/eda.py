"""SG12B. EasyEDA / JiaLiChuang Standard v6.5.51. Native PCB object writer."""
from dim import *
import json, collections, re, itertools, csv
from board import width, VIA
from shapely.geometry import box, Point,LineString
TRACKS=[]
IDS=itertools.count(101)
def gid():return 'gge'+str(next(IDS))
def val(t):return str(round(t/.254,5))
def xp(x):return str(round(4000+x/.254,5))
def yp(y):return str(round(3100+y/.254,5))
def pt(pair):return xp(pair[0])+' '+yp(pair[1])
def seq(points):return ' '.join(map(pt,points))
def track(n,l,w,pts):
    return '~'.join(['TRACK',val(w),str(l),n,seq(pts),gid(),'0'])
def pad(p):
    n=p['net'];x=p['x'];y=p['y'];w=p['w'];h=p['h'];d=p['drill']
    if not p['id']:return '~'.join(['HOLE',xp(x),yp(y),val(d/2),gid(),'0'])
    pts='';holeLen='0';slots='';hr='0'
    if p['rect']:pts=seq([(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)])
    if isinstance(d,list):
        hr=val(d[0]/2);holeLen=val(d[1])
        dy=(d[1]-d[0])/2
        slots=seq([(x,y-dy),(x,y+dy)])
    elif d:hr=val(d/2)
    return '~'.join(['PAD','RECT' if p['rect'] else 'ELLIPSE',xp(x),yp(y),val(w),val(h),'11' if d else str(1+p['layers'][0]),n,p['id'],hr,pts,'0',gid(),holeLen,slots,'Y','0','','',xp(x)+','+yp(y)])
# A single stroke alphabet for copper-safe legend and designators.
glyph={'A':'6041258 37','B':'0625830 35','C':'2068','D':'0615821','E':'2068 35','F':'206 35','G':'206854','H':'06 28 35','I':'02 17 68','J':'02863','K':'06 32 38','L':'068','M':'60428','N':'6082','O':'02680','P':'60253','Q':'02680 48','R':'60253 48','S':'203586','T':'02 17','U':'0682','V':'03752','W':'06482','X':'08 26','Y':'04 247','Z':'0268','0':'02860 26','1':'317 68','2':'025368','3':'0286 35','4':'035 28','5':'203586','6':'206853','7':'027','8':'02860 35','9':'53028','-':'35','+':'35 17','/':'26','.':'78','<':'132 37'}
glyph.update({'A':'63158 35','B':'0612 0253 3586','D':'601586','O':'02860','Q':'02860 48','3':'0286 45','<':'237'})
def text(s,x,y,back=False,kind='L',size=.89,hide=False):
    path=[];step=.86*size
    for i,c in enumerate(s):
        for part in glyph.get(c,'').split():
            for j,d in enumerate(part):
                ix,iy=int(d)%3,int(d)//3
                xx=x+(-1 if back else 1)*((i-(len(s)-1)/2)*step+(ix-1)*size*.29)
                path.append(('M ' if j==0 else 'L ')+pt((xx,y+(iy-1)*size*.5)))
    return '~'.join(['TEXT',kind,xp(x-len(s)*step/2),yp(y+.5*size),val(.13 if size<1.4 else .19),'0','1' if back else '0','4' if back else '3','',val(size),s,' '.join(path),'none' if hide else '',gid(),'','0',''])
def write_board():
    raw=json.loads((BOARD/'routing.json').read_text())
    ls=['1~TopLayer~#FF3333~true~true~true~','2~BottomLayer~#416AFF~true~false~true~','3~TopSilkLayer~#FFDD55~true~false~true~','4~BottomSilkLayer~#66CC33~true~false~true~','5~TopPasteMaskLayer~#808080~false~false~true~','6~BottomPasteMaskLayer~#800000~false~false~true~','7~TopSolderMaskLayer~#800080~false~false~true~0.2','8~BottomSolderMaskLayer~#AA00FF~false~false~true~0.2','9~Ratlines~#6464FF~true~false~true~','10~BoardOutLine~#FF00FF~true~false~true~','11~Multi-Layer~#C0C0C0~true~false~true~','12~Document~#FFFFFF~true~false~true~']
    shape=[track('',10,.1,[(0,0),(W,0),(W,H),(0,H),(0,0)])]
    mask=[[],[]]
    for p in raw['pins']:
        x,y=p['x'],p['y'];w,h=p['w'],p['h']
        g=box(x-w/2,y-h/2,x+w/2,y+h/2) if p['rect'] else Point(x,y).buffer(w/2)
        for s in p['layers']:mask[s].append(g.buffer(.20))
    for _,[x,y] in raw['vias']:
        for s in [0,1]:mask[s].append(Point(x,y).buffer(VIA/2+.16))
    for s,a,b in raw['legend']:
        l=LineString([a,b])
        if not any(g.intersects(l) for g in mask[s]):shape.append(track('',s+3,.135,[a,b]))
    for s,x,y,b,h in [('SG12B',71.5,8,False,2.05),('USB + BLE',71.5,12,False,1.2),('ENIG  R1',71.5,15.3,False,1.05),('SG12B',67,7,True,2),('V1',65,12,True,1),('ANT',25.5,9.6,False,1)]:
        shape.append(text(s,x,y,b,size=h))
    # Pin 1 indications at U2, U3 and TX. Tiny bar on each LED marks DOUT.
    for x,y in [(44.4,5.55),(34.6,10.05),(1.57,16.18)]:
        shape.append(track('',3,.32,[(x-.24,y),(x+.24,y)]))
    for x in X:shape.append(track('',3,.26,[(x+2.15,24.28),(x+2.85,24.28)]))
    for ref,(typ,x,y,b) in raw['footprints'].items():
        pp=[p for p in raw['pins'] if p['ref']==ref]
        if ref.startswith('H'):shape.extend(pad(p) for p in pp);continue
        attr='package'+chr(96)+typ+chr(96)+'Contributor'+chr(96)+'SG12B'+chr(96)
        head='~'.join(['LIB',xp(x),yp(y),attr,'0','',gid(),'2' if b else '1','','','0',''])
        loc={'D':(-4.55,0),'K':(-5.8,3.7),'E':(0,2.6),'L':(0,1.95),'C':(0,-2.24),'R':(0,1.5),'U':(0,0)}[ref[0]]
        xx=x+loc[0];yy=y+loc[1];fs=.83
        if ref=='U3':xx=x+4.2;yy=y-.15
        if ref=='R4':xx=x-1.45;yy=y
        if ref=='U1':xx=12;yy=11
        if ref=='C23':xx=4.7;yy=9.1
        if ref=='C21':xx=52.25;yy=2.75
        if ref=='C22':xx=38;yy=6.3
        if ref in ('R1','R2'):xx=x+3.2;yy=y
        if ref[0]=='L' and int(ref[1:]) in (13,14,15,16):xx=x+3.45;yy=y
        if ref[0]=='C' and 13<=int(ref[1:])<=16:xx=x-2.65;yy=y
        def free(cx,cy):
            a=fs*.45*len(ref)+.09;u=fs/2+.1
            area=box(cx-a,cy-u,cx+a,cy+u)
            if cx-a<.25 or cx+a>W-.25 or cy-u<.25 or cy+u>H-.25:return False
            if any(g.intersects(area) for g in mask[int(b)]):return False
            mask[int(b)].append(area);return True
        ok=False
        for dx,dy in [(0,0),(0,.55),(0,-.55),(1,0),(-1,0),(0,1),(0,-1),(1.8,0),(-1.8,0)]:
            if free(xx+dx,yy+dy):xx+=dx;yy+=dy;ok=True;break
        pieces=[head,text(typ,x,y,b,'N',.75,True),text(ref,xx,yy,b,'P',fs,not ok)]
        pieces.extend(pad(p) for p in pp)
        shape.append('#@$'.join(pieces))
    shape.extend(track(n,l+1,width(n),[a,b]) for n,l,a,b in raw['traces'])
    for n,(x,y) in raw['vias']:shape.append('~'.join(['VIA',xp(x),yp(y),val(VIA),n,val(.15),gid(),'0']))
    doc={'head':{'docType':'3','editorVersion':'6.5.51','newgId':True,'c_para':{},'hasIdFlag':True,'x':4000,'y':3100},'canvas':'CA~3600~3600~#000000~yes~#FFFFFF~10~1200~1200~line~0.3937~mm~0.7874~45~visible~0.19685~4000~3100~0~yes','shape':shape,'layers':ls,'objects':[n+'~true~true' for n in ('All','Component','Prefix','Track','Pad','Via','Hole','Copper_Area','Circle','Arc','Solid_Region','Text','Image','Rect','Dimension','Protractor')]+['Name~true~false'],'BBox':{'x':4000,'y':3100,'width':W/.254,'height':H/.254},'preference':{'hideFootprints':'','hideNets':''},'DRCRULE':{'Default':{'trackWidth':.7,'clearance':.65,'viaHoleDiameter':2.3,'viaHoleD':1.1},'isRealtime':False,'isDrcOnRoutingOrPlaceVia':False,'checkObjectToCopperarea':True,'showDRCRangeLine':True},'netColors':{}}
    dest=BOARD/'SG12B.json';dest.write_text(json.dumps(doc,indent=1),encoding='utf8')
    print(dest,collections.Counter(i.split('~')[0] for i in shape))
    with (BOARD/'SG12B-pad.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Ref','Pin','Net','X mm','Y mm','Layer','Package'])
        for p in raw['pins']:w.writerow([p['ref'],p['id'],p['net'],p['x'],p['y'],'TH' if p['drill'] else 'FB'[p['layers'][0]],raw['footprints'][p['ref']][0]])
if __name__=='__main__':write_board()


