"""Placement clearance checks, separate from copper connectivity and CAM read-back."""
from footprints import *
def check(s):
    problems=[]
    poly=profile()
    P=s['pads']; B=s['bodies']; R=s['parts']
    def name(p):return p['ref']+'.'+p['pin']
    def issue(msg):problems.append(msg)
    shapes=[padshape(p)for p in P];tree=sh.STRtree(shapes)
    antenna=[box(*rf)for rf in s['rf']]
    for a in antenna:
        if poly.intersects(a):issue('Substrate below the U3 antenna')
    supports={f'H{i}':Point(x,y).buffer(2.02,quad_segs=32) for i,x,y in s['holes']}
    for i,p in enumerate(P):
        g=shapes[i];pn=name(p)
        mar=.30 if p['plated']else .43
        if not poly.contains(g) or g.distance(poly.boundary)<mar-.00001:issue(f'{pn} edge {g.distance(poly.boundary):.3f} mm')
        for a in antenna:
            if a.intersects(g):issue(f'{pn} in antenna area')
        for j in tree.query(g,predicate='dwithin',distance=.36):
            if j<=i:continue
            q=P[j]
            if p['z']+q['z']==1:continue
            if not p['plated'] or not q['plated']:req=.20
            elif p['net'] and p['net']==q['net']:req=.10
            else:req=.154
            v=g.distance(shapes[j])
            if v<req-1e-5:issue(f'{pn} - {name(q)} pad gap {v:.3f} < {req}')
        for ref,su in supports.items():
            if ref!=p['ref'] and g.intersects(su):issue(f'{pn} at support {ref}')
    boxes=[box(*b[2:6])for b in B]
    for i,(r,z,*_)in enumerate(B):
        g=boxes[i]
        if r=='U3':
            # Allow only the projecting antenna, including a small setback to the shell.
            if not g.difference(poly).difference(box(87.14,50.94,93.55,68.96)).is_empty:issue('U3 non-RF section outside substrate')
        elif not poly.covers(g)and r not in ['J1','J2','J3']:issue(f'{r} body outside substrate')
        for j in range(i):
            f,l=B[j][:2]
            if z!=l or r==f:continue
            if g.distance(boxes[j])<.139:
                issue(f'{r} - {f} body clearance {g.distance(boxes[j]):.2f}')
        for j in tree.query(g,predicate='dwithin',distance=.13):
            p=P[j]
            if p['z'] not in [2,z] or p['ref']==r:continue
            issue(f'{r} body - {name(p)} land {g.distance(shapes[j]):.2f}')
        for ref,su in supports.items():
            if r!=ref and g.intersects(su):issue(f'{r} body at support {ref}')
        if r!='U3' and any(a.intersects(g)for a in antenna):issue(f'{r} body in antenna area')
        # MX switch bodies have a north light pocket. Body flange rests on the plate.
        if z==0 and not r.startswith('L'):
            for k,(u,v)in enumerate(keys,1):
                if box(u-7,v-7,u+7,v+7).intersects(g):issue(f'{r} below K{k} housing')
    return list(dict.fromkeys(problems))
if __name__=='__main__':
    data=json.loads((OUT/'placement.json').read_text(encoding='utf8'))
    errors=check(data);print(len(errors),'errors');print('\n'.join(errors[:120]))

