"""Independent RS-274X + Excellon writer for SG12B.json. No EDA session or cloud required.
Requires Python 3.11+. All dimensions mm. Regenerates only the named derivative archive.
"""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,math,json,zipfile
HERE=Path(__file__).resolve().parent
SRC=HERE.parents[1]/'电路'/'SG12B.json'
DEST=HERE/'SG12B-independent-CAM.zip'
EXPANSION=.0508
LAYERS={1:'TopLayer.GTL',2:'BottomLayer.GBL',3:'TopSilkLayer.GTO',4:'BottomSilkLayer.GBO',
        5:'TopPasteMaskLayer.GTP',6:'BottomPasteMaskLayer.GBP',7:'TopSolderMaskLayer.GTS',
        8:'BottomSolderMaskLayer.GBS',10:'BoardOutline.GKO'}
def check(v,message):
    if not v:raise ValueError(message)
def fmt(a):return f'{a:.6f}'
def xy(p):return 'X%dY%d'%(round(p[0]*1e6),round(p[1]*1e6))
def artwork(name,recs,digest):
    tools={}
    body=[]
    previous=None
    for ap,start,end in recs:
        d=tools.setdefault(ap,10+len(tools))
        if d!=previous:body.append(f'D{d}*')
        previous=d
        if end is None:body.append(xy(start)+'D03*')
        else:
            body.append(xy(start)+'D02*')
            body.append(xy(end)+'D01*')
    check(body,'Empty '+name)
    return ['G04 SG12B independent CAM - not a native editor export*',
            'G04 Input SHA256 '+digest+'*','G04 Layer '+name+'*',
            '%FSLAX46Y46*%','%MOMM*%','%LPD*%']+['%ADD'+str(t)+a+'*%' for a,t in tools.items()]+['G01*']+body+['M02*']
def drills(sets,plated):
    tname='PLATED' if plated else 'NON_PLATED'
    records=['M48',';SG12B independent CAM not a native editor export',';TYPE='+tname,'METRIC,LZ','G90']
    tools={w:f'T{i:02d}' for i,w in enumerate(sorted(sets),1)}
    records.extend(t+'C'+fmt(w) for w,t in tools.items())
    records+=['%','G05']
    def pt(p):return 'X'+fmt(p[0])+'Y'+fmt(p[1])
    for width,tcode in tools.items():
        records.append(tcode)
        for a,b in sets[width]:
            if b is None:records.append(pt(a))
            else:
                # The two points are arc centres. Total slot length = tool diameter + travel.
                records+=['G00'+pt(a),'M15','G01'+pt(b),'M16','G05']
    return records+['M30']
def generate():
    raw=SRC.read_bytes();j=json.loads(raw.decode('utf-8-sig'))
    digest=hashlib.sha256(raw).hexdigest()
    check(str(j['head']['docType'])=='3','PCB only')
    origin=j['head']['x'],j['head']['y']
    mm=lambda v:round(.254*float(v),5)
    def pt(x,y):return round((float(x)-origin[0])*.254,5),round(98-(float(y)-origin[1])*.254,5)
    def points(s):
        a=s.split();check(len(a)%2==0,'Odd coordinate count')
        return [pt(x,y) for x,y in zip(a[::2],a[1::2])]
    layers=defaultdict(list);holes={True:defaultdict(list),False:defaultdict(list)}
    count=Counter()
    def line(layer,a,b,width):
        check(layer in LAYERS and width>0,'Unsupported stroke')
        layers[layer].append(('C,'+fmt(width),a,b))
    def flash(k,kind,p,w,h):
        check(kind=='RECT' or (kind=='ELLIPSE' and abs(w-h)<1e-6),'Unsupported aperture')
        check(w>0 and h>0,'Invalid size')
        ap=('R,'+fmt(w)+'X'+fmt(h)) if kind=='RECT' else 'C,'+fmt(w)
        layers[k].append((ap,p,None))
    for item in j['shape']:
        for sub in item.split('#@$'):
            s=sub.split('~');kind=s[0]
            count[kind]+=1
            if kind=='LIB':
                check(float(s[4])==0,'Unexpected rotation')
            elif kind=='TRACK':
                k=int(s[2]);path=points(s[4])
                if k==10:check(path==[(0,98),(90,98),(90,0),(0,0),(0,98)],'Wrong outline or coordinate origin')
                for a,b in zip(path,path[1:]):line(k,a,b,mm(s[1]))
            elif kind=='TEXT':
                if s[12]=='none':continue
                check(s[7] in ('3','4') and s[5]=='0','Unexpected text layer or rotation')
                # Absolute M/L glyph paths already reflect the design bottom side.
                tokens=s[11].split();last=None
                check(len(tokens)%3==0,'Unexpected graphic text')
                for i in range(0,len(tokens),3):
                    op,x,y=tokens[i:i+3]
                    check(op in ('M','L'),'Only polygonal layouts supported')
                    pos=pt(x,y)
                    if op=='L':line(int(s[7]),last,pos,mm(s[4]))
                    last=pos
            elif kind=='PAD':
                p=pt(s[2],s[3]);w=mm(s[4]);h=mm(s[5]);d=round(float(s[9])*.508,5)
                check(s[6] in ['1','2','11'] and float(s[11])==0,'Unexpected pad rotation/layer')
                check(bool(d)==(s[6]=='11'),'Through pad disagreement')
                sides=(1,2) if d else (int(s[6]),)
                for k in sides:
                    flash(k,s[1],p,w,h)
                    flash(k+6,s[1],p,w+2*EXPANSION,h+2*EXPANSION)
                    if not d:flash(k+4,s[1],p,w,h)
                if d:
                    check(s[15]=='Y','Unexpected NPTH pad')
                    if s[14]:
                        a,b=points(s[14])
                        check(abs(math.dist(a,b)+d-mm(s[13]))<.0001,'Slot overall length inconsistent')
                        holes[True][d].append((a,b))
                    else:holes[True][d].append((p,None))
            elif kind=='HOLE':
                p=pt(s[1],s[2]);d=round(float(s[3])*.508,5)
                holes[False][d].append((p,None))
                for k in (7,8):flash(k,'ELLIPSE',p,d+2*EXPANSION,d+2*EXPANSION)
            elif kind=='VIA':
                p=pt(s[1],s[2]);size=mm(s[3]);d=round(float(s[5])*.508,5)
                for k in (1,2):flash(k,'ELLIPSE',p,size,size)
                holes[True][d].append((p,None))
            else:raise ValueError('Unsupported artwork token: '+kind)
    check(count['LIB']==82 and count['PAD']==257 and count['HOLE']==66,'Incorrect revision')
    check(len(layers[10])==4 and sum(b is not None for seq in holes[True].values() for a,b in seq)==8,'Unexpected slots or outline')
    def store(z,name,records):
        meta=zipfile.ZipInfo(name)
        meta.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(meta,('\r\n'.join(records)+'\r\n').encode('ascii'))
    with zipfile.ZipFile(DEST,'w') as z:
        for k,name in LAYERS.items():store(z,'Gerber_'+name,artwork(name,layers[k],digest))
        for yes in (True,False):store(z,'Drill_'+('PTH' if yes else 'NPTH')+'_Through.DRL',drills(holes[yes],yes))
    print(DEST.name,hashlib.sha256(DEST.read_bytes()).hexdigest())
    print(count)
if __name__=='__main__':generate()

