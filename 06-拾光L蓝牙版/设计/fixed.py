"""Fixed USB pairs, ESD pass-through and resonator. Everything in mm, front view."""
from board import *
def at(r,k):
    p=next(p for p in pads if p['ref']==r and p['pin']==str(k))
    return p['x'],p['y']
def T(n,*pts,w=.25,z=1):
    tr(n,z,w,pts)
def usb():
    # Connector mirrors are joined locally, the redundant contacts do not run back to the hub.
    for n,r in [('HU','J1'),('HC','J2')]:
        def local(t,v):return (103.25+t,6.86+v) if r=='J1'else(xr-6.86-v,29.15+t)
        for v,net,p,q in [(1,n+'M',-.75,.25),(-1,n+'P',-.25,.75)]:
            # On D- the first leg is part of the wider feed below. Do not double-count overlapping traces.
            branch=[local(p,0),local(p,v*.75),local(p+.20,v*.95),local(q-.20,v*.95),local(q,v*.75),local(q,0)]
            T(net,*branch[1 if v==1 else 0:],w=.18)
        for sgn,k,t in [(-1,'M',-.75),(1,'P',.75)]:
            T(n+k,local(t,0),local(t,1.45),local(sgn*.95,1.65),local(sgn*.95,2.69 if r=='J1'else xr-6.86-113.27),w=.23)
    for j,n in enumerate(['HU','HC','HA'],1):
        for i,sfx in enumerate(['P','M']if j==1 else ['M','P']):
            T(n+sfx,at('TVS'+str(j),1+2*i),at('TVS'+str(j),6-2*i))
    # Upstream GND-reference corridor on L1, over L2 signal.
    T('HUM',at('TVS1',3),(102.30,14.00),(100.80,15.50),(99.91,15.50),(97.8725,17.5375),at('U2',15))
    T('HUP',at('TVS1',1),(104.2,12.77),(98.5075,18.4625),at('U2',16))
    # Two external downstream routes, shortest branch to C. CH334U port 4 and 3 respectively.
    T('HCM',at('U2',4),(104.2225,25.72),(106.4425,27.94),(106.62,27.94),(108.35,26.21),(108.50,26.21),(110.49,28.20),at('TVS2',6))
    T('HCP',at('U2',5),(103.5875,25.75),(106.3875,28.55),(108.1,28.55),(109.65,30.10),at('TVS2',4))
    trim=0.28 if COMPACT else .21
    T('HAM',at('U2',6),(102.9525,25.82),(106.1425,29.01),(107.36,29.01),(110.73,32.38),(110.73,32.86),(111.50,33.63),(112.75+trim,33.63),(113.15+trim,34.03),(113.15+trim,34.48),(112.75+trim,34.88),(111.50,34.88),(110.73,35.65),(110.73,39.78),(109.89,40.62),at('TVS3',6))
    T('HAP',at('U2',7),(102.3175,25.875),(105.9325,29.49),(107.16,29.49),(110.26,32.59),(110.26,39.58),(109.34,40.50),(108.29,40.50),(107.99,40.80),at('TVS3',4))
    T('HAM',at('TVS3',1),(109.89,45.28),(112.26,47.65),at('J3',2))
    T('HAP',at('TVS3',3),(107.99,45.04),(112.60 if not COMPACT else 112.35,49.65 if not COMPACT else 49.40),at('J3',3))
    # USB FS, internal ROM downloader on the second port. Two parallel layer transitions.
    for sign,pol,pin,r in [(1,'M',8,'R29'),(-1,'P',9,'R30')]:
        net='HD'+pol
        st=at('U2',pin)
        xc=101.36+sign*.45
        x=99.35+sign*.21
        y=27.2+sign*.14
        x2=101.235+sign*.21
        x3=101+sign*.75
        T(net,st,(st[0],26),(xc,26+abs(st[0]-xc)),(xc,26.7),w=.19)
        via(net,xc,26.7)
        T(net,(xc,26.7),(xc,y),(x,y+xc-x),(x,47.15-sign*.12),(x2,47.15-sign*.12+x2-x),(x2,61.65),(x3,61.65+abs(x2-x3)),at(r,1),w=.19,z=0)
        name='C3_D'+pol
        T(name,at(r,2),(x3,66.86),w=.19,z=0)
        via(name,x3,66.86)
        T(name,(x3,66.86),at('U3',13 if sign>0 else 14),w=.19)
    # FS MCU crossover, two small vias in D+, balanced breakout.
    T('HKM',at('U2',10),(100.4125,26.15),(94.1125,32.45),at('U1',32),w=.205)
    T('HKP',at('U2',11),(99.7775,26.10),(94.1775,31.70),(92.60,31.70),w=.205)
    via('HKP',92.60,31.70)
    T('HKP',(92.60,31.70),(91.15,33.15),(90.60,33.15),w=.205,z=0)
    via('HKP',90.60,33.15)
    T('HKP',(90.60,33.15),(89.50,33.15),(89.30,32.95),at('U1',33),w=.205)
    # Crystal, 12 MHz, WCH internal CL.
    T('XO',at('U2',2),(105.4925,23.53),(106.3625,22.66),at('Y1',3),w=.18)
    T('XI',at('U2',3),(104.8575,25.52),(105.0375,25.70),(109.66,25.70),at('Y1',1),w=.18)
    # Tight GND stitching for EP of ESP32. No open via in paste.
    for y in [59.81,60.91,62.01]:T('GND',(99.35,y),(101.55,y),w=.29)
    T('GND',(100.45,59.81),(100.45,62.01),w=.29)
def preset():
    usb()
if __name__=='__main__':
    preset()
    from placement import check
    errors=check(scene())
    print(len(errors),'placement',*errors[:12],sep='\n')
    from verify import copper
    errors=copper(scene(),continuity=False)
    print(len(errors),'clearance',*errors[:35],sep='\n')
    for n in ['HU','HC','HA','HK','HD']:
        print(n,*[round(sum(math.hypot(u-x,v-y)for t,z,w,x,y,u,v in tracks if t==n+s),3)for s in 'MP'])

