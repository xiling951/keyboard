"""Reserve short low-resistance supply paths before routing branches.
Routes are produced at the negotiated engine's grid pitch and checked later as exact vectors."""
from route import *
# Contacts preconnected in short, local bypass groups.
links={}
def local_bypass():
    pts={p['ref']+'.'+p['pin']:p for p in pads}
    # Give pin 35 a short via inside the exposed space of the LQFP.
    # The V5 trunk otherwise blocks its only escape beside SWDIO.
    tr('GND',1,.20,[(87.8,34),(86.4,34)])
    via('GND',86.4,34)
    links['U1.35']=([pts['U1.35']],[key(86.4,34,z)for z in (0,1)])
    # Prioritize the MCU supply pins and their immediately adjacent components.
    for source,target in [('U1.36','C4.1'),('U1.24','C3.1'),('U1.23','C3.2'),('U1.48','C1.1'),
                          ('U1.47','C5.2'),('U1.1','C6.1'),('U1.9','C2.1'),('U1.8','C2.2')]:
        p,q=pts[source],pts[target]
        n=p['net']
        assert n==q['net']
        w=.21
        m=mask_for(n,w)
        r=walk(m,seeds(p),q,n,cv=370)
        if isinstance(r,int) or len(r)>65:continue
        connect(n,w,r,m)
        for ref in (source,target):links[ref]=([p,q],r.tolist())
def rails():
    local_bypass()
    # Start at each energy source. Control key consumer order, keep the main feeds wide.
    # Reference-projection keepouts imposed by mask_for are always active.
    plans=[
        ('V5','U4.1',('U5.6','U7.1','U2.20','C12.1','C11.1','C23.1','U7.3')),
        ('V33','U7.5',('U3.1','C13.1','C14.1','C36.1','C37.1','C24.1')),
    ]
    seeds_by_net={}
    for n,source,ends in plans:
        data={p['ref']+'.'+p['pin']:p for p in bynet()[n]}
        anchor=data[source]
        ss=seeds(anchor)
        for k,q in enumerate(ends):
            wide=(k==0 or (n=='V5' and k==1))
            scales=([.45,.38,.31]if wide else [.33,.28,.21])
            for w in scales:
                m=mask_for(n,w)
                r=walk(m,ss,data[q],n,cv=510)
                if isinstance(r,int):continue
                connect(n,w,r,m)
                ss.extend(r.tolist());ss.extend(seeds(data[q]))
                break
            else:raise RuntimeError('Supply connection failed '+q)
        seeds_by_net[n]=([data[t]for t in [source,*ends]],list(dict.fromkeys(ss)))
    # Fixed 3 x 3 module EP copper in fixed.py already connects these nine pads.
    # Starting the ground tree here avoids duplicating the links with nominal grid segments.
    ep=[p for p in bynet()['GND']if p['ref']=='U3'and p['pin']=='19']
    assert len(ep)==9
    seeds_by_net['GND']=(ep,[t for p in ep for t in seeds(p)])
    return seeds_by_net
if __name__=='__main__':
    preset();summary=rails()
    print({n:len(ss) for n,(_,ss)in summary.items()})
    print('supply vias',[(n,x,y)for n,x,y,*_ in vias if n in ('V5','V33')])
    print(copper(scene(),False)[:6])
    for n in ['V5','V33']:
        for t in tracks:
            if t[0]==n and t[2]<.25:print('narrow branch',t)
