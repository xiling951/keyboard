"""Prepare ref marks, polarity and copper boundaries. Avoid solder openings on both faces."""
from footprints import *
from shapely.ops import unary_union
import csv
def finish(s):
    # The raw negotiated solution is preserved separately. Only deterministic ground stitching
    # and printable silk are added here.
    from stitch import improve
    improve(s)
    left=x0-.8
    # Keep PCB antenna and open edge entirely clear of copper flooding.
    area=[[left,-.8],[xt+.8,-.8],[xt+.8,94.6],[85.3,94.6],[85.3,69.75],[93.53,69.75],[93.53,50.08],[85.3,50.08],[85.3,58.45],[left,58.45]]
    s['pours']=[area,area]
    board=profile().buffer(-.32)
    marked=[[],[]];body=[[],[]]
    for p in s['pads']:
        g=padshape(p)
        for z in (0,1)if p['z']==2 else [p['z']]:marked[z].append(g.buffer(.18))
    for r,z,x,y,a,b,height in s['bodies']:body[z].append((r,box(x,y,a,b).buffer(.08)))
    for i,x,y in s['holes']:
        for z in [0,1]:marked[z].append(Point(x,y).buffer(2.05))
    # The copper on vias is tented. Do not put letter strokes over the hole.
    for _,x,y,*_ in s['vias']:
        for z in [0,1]:marked[z].append(Point(x,y).buffer(.18,quad_segs=8))
    clip=[board.difference(unary_union(q)) for q in marked]
    # Always start from the component stencil rather than re-clipping a previous result.
    s['silk']=[[r,z,x,y,a,b,max(.16,w)]for r,z,x,y,a,b,w in json.loads((OUT/'placement.json').read_text(encoding='utf8'))['silk']]
    # A clock index on three sides of the name area, a ready visual check for front/back.
    for z in [0,1]:
        for center in [96.82,112.98]:
            for dx,h in [(-1,.65),(0,1.16),(1,.65)]:
                s['silk'].append(['badge',z,center+dx-.27,89.65+h,center+dx+.27,89.65-h,.20])
    lines=[]
    for r,z,x,y,a,b,w in s['silk']:
        g=LineString([(x,y),(a,b)])
        if g.length<.001:continue
        clean=g.intersection(clip[z])
        for t in sh.get_parts(clean):
            if t.geom_type=='LineString'and t.length>=.24:
                x0l,y0l=t.coords[0];x1l,y1l=t.coords[-1]
                lines.append([r,z,*xy(x0l,y0l),*xy(x1l,y1l),max(w,.153)])
                marked[z].append(t.buffer(w/2+.11,quad_segs=8))
    s['silk']=lines
    texts=[]
    fixed=[sh.STRtree(m)for m in marked]
    bodies=[sh.STRtree([t for r,t in m])for m in body]
    label=[[],[]]
    def tryit(z,x,y,txt,sz=1.05,ang=0,ref='',allow=False,record=True):
        # Pro's default stroke font is ~0.56 of the nominal font size in cap height.
        # Reserve the rendered character bounds plus margins and avoid solder and assembly lands.
        sz=1.86 if len(txt)<4 else 1.88
        wid=len(txt)*.665*sz+.26;h=.80*sz+.14
        if ang%180:h,wid=wid,h
        g=box(x-wid/2,y-h/2,x+wid/2,y+h/2)
        if not board.contains(g)or len(fixed[z].query(g,predicate='intersects')):return False
        if not allow:
            for idx in bodies[z].query(g,predicate='intersects'):
                if body[z][idx][0]!=ref:return False
        if any(t.intersects(g)for t in label[z]):return False
        label[z].append(g.buffer(.12))
        if record:texts.append([z+3,*xy(x,y),txt,sz,ang])
        return True
    # Reserve a native editor inscription, to be added by the JLCEDA MCP, not by the source writer.
    for z in [0,1]:label[z].append(box(98.0,88.45,111.80,90.93))
    tryit(1,104.9,89.70,'REV '+CFG['revision'],1.40)
    # Show connector directions on the accessible faces.
    for z,x,y,text,ang in [(0,104.95,1.65,'IN',0),(0,120.60,50.25,'OUT A',90),(0,111.36,24.45,'OUT C',0),(1,112.2,65.0,'C3  UART',0),(1,84.1,41.97,'SWD',0),(1,81.0,44.21,'DFU',0),(0,max(14.5,x0+10),53.27,'5  DO  G',0),(1,94.7,64,'BLE',90)]:
        for dx,dy in [(0,0),(-.8,0),(.8,0),(0,-.8),(0,.8),(-2,0),(0,1.6),(0,-1.6)]:
            if tryit(z,x+dx,y+dy,text,1.10,ang,allow=text in ['OUT C','BLE']):break
    refs=[];invisible=[]
    def refkey(r):return 0 if r.startswith(('U','J','TP','TVS','Y'))else (1 if r.startswith(('D','K','E'))else 2)
    for r in sorted(s['parts'],key=refkey):
        t=s['parts'][r];x,y=t['x'],t['y'];z=t['side']
        if r.startswith('H'):continue
        if r.startswith('K'):z=0
        coords=[]
        if r.startswith('K'):coords=[(x-.2,y+7.52,0),(x+.4,y+7.48,0),(x+.85,y+6.66,0),(x,y+6.21,0),(x,y+4,0),(x-3.5,y-4.42,0)]
        if r.startswith('E'):coords=[(x,y-3.24,0),(x,y,0),(x,y+3,0)]
        gs=[g for rr,g in body[z]if rr==r]
        if gs:x1,y1,x2,y2=unary_union(gs).bounds
        else:x1,y1,x2,y2=x-1,y-.7,x+1,y+.7
        for extra in [.2,.8,1.4]:
            for d in [0,-.70,.70,-1.4,1.4,-2.1,2.1]:
                coords.extend([(x+d,y1-1.04-extra,0),(x+d,y2+1.04+extra,0),(x1-1.12-extra,y+d,90),(x2+1.12+extra,y+d,90)])
        for xx,yy,ang in coords:
            if tryit(z,xx,yy,r,.97,ang):
                refs.append(r);break
        else:
            if tryit(z,x,y,r,.97,0,r):refs.append(r)
            else:
                more=[(x,y,ang)for ang in [90,0]]+[(x+d,y+e,ang)for d,e in [(0,2.75),(0,-2.75),(2.75,0),(-2.75,0),(2,2),(2,-2),(-2,2),(-2,-2)]for ang in (0,90)]
                if any(tryit(z,a,b,r,.90,ang,r)for a,b,ang in more):refs.append(r)
                else:invisible.append(r)
    s['text']=texts
    s['stamp']=dict(text=NAME+' '+CFG['revision'],x=104.9,y=89.70,size=1.92)
    # Canonical JSON field order, whether applied to a fresh route or a prior silk pass.
    s['local_ground']=s.pop('local_ground')
    (QA/'silk.json').write_text(json.dumps(dict(labels=len(refs),unplaced=invisible,native_stamp=s['stamp'],annotations=[q for q in texts if q[3]not in refs]),ensure_ascii=False,indent=2),encoding='utf8')
    print('Artwork',len(lines),'marks',len(texts),'labels. Unplaced refs',invisible,flush=True)
    return s
if __name__=='__main__':
    p=OUT/'layout.json'
    s=finish(json.loads(p.read_text(encoding='utf-8')))
    save(p,s)

