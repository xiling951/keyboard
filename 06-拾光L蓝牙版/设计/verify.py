"""Independent vector geometry and net graph checks. Dimensions in mm. Uses exact round caps."""
from footprints import *
from collections import Counter,defaultdict
import itertools
def copper(layout,continuity=True,log=None,required=.154):
    bad=[];poly=profile();obs=[];drills=[];pins=defaultdict(list);minima={}
    def put(n,z,g,kind,label):
        i=len(obs);obs.append((n,z,g,kind,label));return i
    for p in layout['pads']:
        label=p['ref']+'.'+p['pin']
        i=put(p['net'],p['z'],padshape(p),'pad'if p['plated']else'npth',label)
        if p['net']:pins[p['net']].append(i)
        if p['drill']:drills.append((label,drillshape(p)))
    for i,(n,z,w,x,y,u,v)in enumerate(layout['tracks']):
        if w<.152:bad.append(n+' trace too narrow')
        put(n,z,LineString([(x,y),(u,v)]).buffer(w/2,quad_segs=24),'trace',f'{n}@{x:.3f},{y:.3f}>{u:.3f},{v:.3f}')
    for n,x,y,o,d in layout['vias']:
        if d<.30-.00001 or o-d<.30-.00001:bad.append(n+' via below .60/.30')
        name=f'{n}via@{x},{y}'
        put(n,2,Point(x,y).buffer(o/2,quad_segs=32),'via',name)
        drills.append((name,Point(x,y).buffer(d/2,quad_segs=32)))
    ps=list(range(len(obs)))
    def root(j):
        while ps[j]!=j:ps[j]=ps[ps[j]];j=ps[j]
        return j
    def link(a,b):ps[root(a)]=root(b)
    tree=sh.STRtree([o[2] for o in obs])
    inner=poly.buffer(-.30)
    antenna=[box(*q)for q in layout['rf']]
    for i,(n,z,g,k,label)in enumerate(obs):
        if not inner.covers(g):bad.append(label+' violates edge '+str(round(g.distance(poly.boundary),4)))
        if any(ant.intersects(g)for ant in antenna):bad.append(label+' RF keepout')
        for j in tree.query(g,predicate='dwithin',distance=.4):
            if i>=j:continue
            m,l,h,t,other=obs[j]
            if z+l==1:continue
            dist=g.distance(h)
            if n and n==m:
                if dist<1e-6:link(i,j)
                if {k,t}=={'via','pad'} and dist<.049:bad.append(label+' via-to-land '+other+' '+str(round(dist,4)))
                continue
            if not n and not m and k==t=='npth':continue
            need=(.309 if 'trace' in [k,t]else .195) if 'npth'in [k,t]else required
            if dist<need-1e-6:bad.append(label+' / '+other+f' {dist:.4f} < {need}')
            mode='-'.join(sorted([k,t]))
            if mode not in minima or minima[mode][0]>dist:minima[mode]=[round(dist,6),label,other]
    tree=sh.STRtree([q[1]for q in drills])
    for i,(s,g)in enumerate(drills):
        for j in tree.query(g,predicate='dwithin',distance=.265):
            if j>i:bad.append(s+' drill gap to '+drills[j][0]+f" {g.distance(drills[j][1]):.4f}")
    if continuity:
        for net,l in pins.items():
            roots=defaultdict(list)
            for i in l:roots[root(i)].append(obs[i][-1])
            if len(roots)>1:bad.append(f'{net} {len(roots)} isolated groups '+str([q[0]for q in roots.values()])[:142])
            if len(l)<2:bad.append(net+' single endpoint')
        connected={root(i)for s in pins.values()for i in s}
        for i,(n,z,g,k,label)in enumerate(obs):
            if k in ['via','trace']and root(i) not in connected:bad.append(label+' isolated copper')
    if log is not None:log.update(minimum_clearances=minima,drill_count=len(drills),nets=len(pins))
    return bad
def audit(layout):
    from placement import check
    result=dict(board=layout['name'],parts=len(layout['parts']),tracks=len(layout['tracks']),vias=len(layout['vias']))
    result['placement']=check(layout)
    result['copper']=copper(layout,log=result)
    result['ok']=not(result['placement']or result['copper'])
    (QA/'geometry.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
    print('Check',result['ok'],len(result['placement']),'placement,',len(result['copper']),'copper. Segments',result['tracks'],'vias',result['vias'])
    if not result['ok']:print(*(result['placement']+result['copper'])[:18],sep='\n');raise SystemExit(1)
if __name__=='__main__':audit(json.loads((OUT/'layout.json').read_text(encoding='utf8')))

