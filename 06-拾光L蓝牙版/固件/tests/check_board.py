"""Compare exported placement data with pin and mechanical expectations.
Does not import board.py, modify a design, or validate the copper routing.
Usage: python tests/check_board.py path/to/C/placement.json [path/to/S/placement.json]
"""
import sys,json,math
from pathlib import Path
from collections import defaultdict
if len(sys.argv)<2 or not __debug__:raise SystemExit(__doc__)
def check(path):
    obj=json.loads(path.read_text(encoding="utf8"))
    parts=obj["parts"]
    pins=defaultdict(dict)
    allpads=defaultdict(list)
    for p in obj["pads"]:
        r=p['ref']
        x=p["x"]-parts[r]["x"];y=p["y"]-parts[r]["y"]
        angle=math.radians(parts[r]["rot"])
        a=x*math.cos(angle)+y*math.sin(angle);b=y*math.cos(angle)-x*math.sin(angle)
        if parts[r]['side']:a=-a
        q=(p['net'],round(a,4),round(b,4))
        allpads[r].append((p,q))
        if p["pin"]:pins[r][p["pin"]]=q
    def pin(ref,id,net,pos=None):
        name,x,y=pins[ref][str(id)]
        assert name==net,(ref,id,name,net)
        if pos is not None:assert math.dist((x,y),pos)<.001,(ref,id,(x,y),pos)
    def nets(ref,seq):
        for i,n in enumerate(seq.split(),1):pin(ref,i,n.replace("-",""))
    nets("U1","V33 - - - - - NRST GND V33 ROW0 ROW1 ROW2 ROW3 - - - PIX - E1A E1B E2A E2B GND V33 "
              "E3A E3B E4A E4B - BLE_RX BLE_TX HKM HKP SWDIO GND V33 SWCLK - - COL0 COL1 COL2 COL3 BOOT ENC_12 ENC_34 GND V33")
    for i,pos in zip((1,12,13,24,25,36,37,48),[(-4.25,-2.75),(-4.25,2.75),(-2.75,4.25),(2.75,4.25),(4.25,2.75),(4.25,-2.75),(2.75,-4.25),(-2.75,-4.25)]):
        assert pins["U1"][str(i)][1:]==pos
    nets("U2","GND XO XI HCM HCP HAM HAP HDM HDP HKM HKP GND H33 - HUM HUP - - GND V5 H33 - - - PON_N OC_N - GND")
    nets("U3","V33 C3_EN BLE_RX BLE_TX - - C3_IO8 C3_BOOT GND - C3_RX0 C3_TX0 C3_DM C3_DP - C3_IO2 - - GND")
    for i,(a,b) in [(1,(-8.75,-2.9)),(9,(-8.75,9.1)),(10,(8.75,9.1)),(18,(8.75,-2.9))]:
        assert pins["U3"][str(i)][1:]==(a,b)
    assert {(x,y) for p,(net,x,y) in allpads["U3"] if p["pin"]=="19" and net=="GND"}=={
        (x,y) for x in [-.14,.96,2.06] for y in [2.2,3.3,4.4]}
    for r,v,pkg,angle in [("C6","1u","0603",270),("C13","10u","0805",180),
                          ("C36","10u","0805",0),("C37","10u","0805",0)]:
        nets(r,"V33 GND")
        part=parts[r]
        assert (part["value"],part["pkg"],part["rot"],part["side"],part["dnp"])==(v,pkg,angle,1,False)
    nets("TP1","V33 SWDIO SWCLK NRST GND");nets("TP2","V33 BOOT")
    nets("TP4","GND C3_RX0 C3_TX0 C3_EN C3_BOOT V33")
    nets("R29","HDM C3_DM");nets("R30","HDP C3_DP")
    nets("U4","V5 GND SYS_FAULT SYS_EN SYS_LIM VBUS")
    nets("U5","PORT5 GND RAW_OC_N PON_N EXT_LIM V5")
    nets("U6","PORT5 PORT5 GND PORT5 RAW_OC_N - - IREF CCC1 GND CCC2 TYPE5 GND")
    nets("U7","V5 GND V5 - V33");nets("U8","GND PIX GND PX5 V5")
    for r,num,a,pitch in [("U2",14,2.75,.635),("U6",6,.95,.5),("U4",3,1.31,.95),("U5",3,1.31,.95)]:
        for i in range(num):
            y=(i-(num-1)/2)*pitch
            for number,x in [(i+1,-a),(num*2-i,a)]:assert math.dist(pins[r][str(number)][1:],(x,y))<.001
    nets("Q1","START GND SYS_EN");nets("R12","VBUS START");nets("C17","START GND")
    nets("R31","VBUS SYS_EN");nets("R32","GND START")
    nets("R4","H33 RAW_OC_N")
    nets("Q2","RAW_OC_N GND OC_DIS");nets("R34","OC_DIS OC_RC")
    nets("R33","H33 OC_RC");nets("C34","OC_RC GND");nets("C35","H33 GND")
    nets("U9","- OC_RC GND OC_N H33")
    assert {(p["ref"],p["pin"]) for p in obj["pads"] if p["net"]=="OC_N"}=={("U9","4"),("U2","26")}
    assert {(p["ref"],p["pin"]) for p in obj["pads"] if p["net"]=="RAW_OC_N"}=={
        ("R4","2"),("U5","3"),("U6","5"),("Q2","1")}
    for r,v in [("R33","47K"),("R34","330"),("C34","1u"),("C35","100n"),("C16","10u")]:
        assert parts[r]["value"].startswith(v),(r,v)
    for r in ("C19","C20","C32","C33"):
        assert parts[r]["value"].startswith("100u")
        nets(r,"PORT5 GND")
    nets("R11","SYS_LIM GND");nets("R13","EXT_LIM GND");nets("R14","IREF GND")
    for r,value in [('U4','CH217A'),('U5','CH217A'),('R11','120K'),('R13','249K'),('R14','100K'),('R9','5K1'),('R10','5K1')]:
        assert parts[r]['value'].startswith(value)
    nets("R9","CCU1 GND");nets("R10","CCU2 GND")
    for j,stem,bus,cc,rot in [("J1","HU","VBUS","CCU",180),("J2","HC","TYPE5","CCC",270)]:
        assert parts[j]["side"]==1 and parts[j]["rot"]==rot
        assert {q[1:] for p,q in allpads[j] if not p['pin'] and p['drill']==.6}=={(-2.89,-5.79),(2.89,-5.79)}
        for key,net,x in [('A1B12','GND',-3.2),('A4B9',bus,-2.4),('B8','',-1.75),('A5',cc+'1',-1.25),
                          ('B7',stem+'M',-.75),('A6',stem+'P',-.25),('A7',stem+'M',.25),('B6',stem+'P',.75),
                          ('A8','',1.25),('B5',cc+'2',1.75),('A9B4',bus,2.4),('A12B1','GND',3.2)]:
            pin(j,key,net,(x,-6.86))
        for k in range(1,5):pin(j,"SH"+str(k),"GND")
    assert parts["J3"]["side"]==1 and parts["J3"]["rot"]==270
    for i,(net,x) in enumerate(zip(("PORT5","HAM","HAP","GND"),(-3.5,-1,1,3.5)),1):pin("J3",i,net,(x,-10.05))
    pin("J3","SH1","GND",(-6.55,-7.45));pin("J3","SH2","GND",(6.55,-7.45))
    assert sorted(p["drill"] for p,_ in allpads["J3"])==[.90]*4+[2.30]*2
    print("CHECK - C5 J3 drill diameters 4 x 0.90 / 2 x 2.30, C6 B270, C13 B180, C36/C37 B0, V33 to GND")
    nets("TVS1","HUP GND HUM HUM VBUS HUP")
    nets("TVS2","HCM GND HCP HCP TYPE5 HCM")
    nets("TVS3","HAM GND HAP HAP PORT5 HAM")
    compact=obj["variant"]=="compact"
    if compact:
        nets("J5","SW1 SW5 SW9 COL0");nets("J6","GND V5 DI9 DI13")
    for i in range(1,17):
        nets(f"D{i}",f"ROW{(i-1)//4} SW{i}")
        j=(i-1)%4
        if i<=12:
            if compact and not j:
                assert f"K{i}" not in parts
                continue
            ref=f"K{i}"
            pin(ref,1,f"COL{j}",(-7.085,2.54));pin(ref,2,f"SW{i}",(5.842,5.08))
            assert {q[1:] for p,q in allpads[ref] if p["drill"]==3}=={(-3.81,2.54),(2.54,5.08)}
        else:
            ref=f"E{j+1}"
            pin(ref,"A",ref+"A",(-2.5,7.5));pin(ref,"B",ref+"B",(2.5,7.5));pin(ref,"C","GND",(0,7.5))
            pin(ref,"D",f"COL{j}",(-2.5,-7));pin(ref,"E",f"SW{i}",(2.5,-7))
            assert all(p["drill"]==[1.55,3.80] for p,q in allpads[ref] if p["pin"].startswith("MP"))
            for k,s in enumerate("AB"):
                bias="ENC_12" if j<2 else "ENC_34"
                r=f"R{17+j*2+k}"
                nets(r,f"{bias} {ref}{s}")
                assert parts[r]["value"].startswith("2K4")
            r=f"R{25+j}"
            nets(r,f"COL{j} V33")
            assert parts[r]["value"].startswith("3K3")
    order=[4,3,2,6,7,8,12,11,10,9,5,1]+list(range(13,25))
    nets("R15","PX5 DI4");nets("J4","V5 PIX_EXT GND")
    for i,idx in enumerate(order):
        ref="L"+str(idx)
        if compact and idx in [1,5,9]:
            assert ref not in parts
            continue
        out="DI"+str(order[i+1]) if i<23 else "PIX_EXT"
        pin(ref,1,out,(.915,.55));pin(ref,2,"GND",(.915,-.55))
        pin(ref,3,"DI"+str(idx),(-.915,-.55));pin(ref,4,"V5",(-.915,.55))
    print(f"PASS - {obj['name']} {path.name}: {len(parts)} refs, {len(obj['pads'])} pads, pin assignments and transformed positions checked")
    a=obj['rf'][0]
    def clearance(p):return math.hypot(max(a[0]-p["x"],p["x"]-a[2],0),max(a[1]-p["y"],p["y"]-a[3],0))
    near=sorted((round(clearance(p),2),p["ref"]+"."+p["pin"]) for p in obj["pads"] if p["ref"]!="U3" and p["net"])
    print(f"CHECK - nearest other pad centres to antenna rectangle (mm): {near[:4]}")
    print("CHECK - EC11 bracket slot (mm):",next(p["drill"] for p,q in allpads["E1"] if p["pin"]=="MP1"))
for filename in sys.argv[1:]:check(Path(filename))
