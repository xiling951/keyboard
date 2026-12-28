"""SG12L. Read-only on delivered input. Stdlib only. --emit creates new supporting CSV files once."""
from pathlib import Path
import csv, gzip, hashlib, io, json, math, re, sys
from collections import defaultdict

HERE=Path(__file__).resolve().parent
HOME=HERE.parents[2]
SIM=HOME/'核验/供电仿真'
def check(ok,why):
    if not ok:raise ValueError(why)
def read(q):return q.read_text(encoding='utf-8-sig')
def digest(q):return hashlib.sha256(q.read_bytes()).hexdigest()
def rows(q):return list(csv.DictReader(read(q).splitlines()))
def fold(q):
    return re.sub(r'\s+','',re.sub(r'//[^\n]*','',read(q)))
def emit(name,records):
    fp=io.StringIO(newline='')
    csv.writer(fp,lineterminator='\n').writerows(records)
    data=fp.getvalue().encode('utf-8-sig')
    f=HERE/name
    if '--emit'in sys.argv and not f.exists():
        with f.open('xb')as dst:dst.write(data)
    check(f.read_bytes()==data,name+' differs')
    print(name,len(records)-1,'rows matched')
def pairs(z):return dict(enumerate(z.split(),start=1))
expect={
'U1':('STM32F072CBT6',{1:'V33',30:'BLE_RX',31:'BLE_TX',32:'HKM',33:'HKP'}),
'U2':('CH334U',pairs('GND XO XI HCM HCP HAM HAP HDM HDP HKM HKP GND H33 - HUM HUP - - GND V5 H33 - - - PON_N OC_N - GND')),
'U3':('ESP32-C3-WROOM-02-N4',{1:'V33',2:'C3_EN',3:'BLE_RX',4:'BLE_TX',13:'C3_DM',14:'C3_DP'}),
'U4':('CH217A',pairs('V5 GND SYS_FAULT SYS_EN SYS_LIM VBUS')),
'U5':('CH217A',pairs('PORT5 GND RAW_OC_N PON_N EXT_LIM V5')),
'U6':('TPS25821DSSR',pairs('PORT5 PORT5 GND PORT5 RAW_OC_N - - IREF CCC1 GND CCC2 TYPE5 GND')),
'U7':('AP2112K-3.3',pairs('V5 GND V5 - V33')),
'U8':('SN74AHCT1G125DBVR',pairs('GND PIX GND PX5 V5')),
'U9':('SN74LVC1G14DBVR',pairs('- OC_RC GND OC_N H33')),
'Q2':('2N7002',pairs('RAW_OC_N GND OC_DIS')),
'R3':('10K',pairs('H33 PON_N')),
'R4':('10K',pairs('H33 RAW_OC_N')),
'R11':('120K 1%',pairs('SYS_LIM GND')),
'R13':('249K 1%',pairs('EXT_LIM GND')),
'R14':('100K 0.5%',pairs('IREF GND')),
'R33':('47K',pairs('H33 OC_RC')),
'R34':('330',pairs('OC_DIS OC_RC')),
'C34':('1u',pairs('OC_RC GND')),
'J1':('TYPE-C-31-M-12',{'A4B9':'VBUS','A9B4':'VBUS','A5':'CCU1','B5':'CCU2'}),
'J2':('TYPE-C-31-M-12',{'A4B9':'TYPE5','A9B4':'TYPE5','A5':'CCC1','B5':'CCC2'}),
'J3':('USB-A-F-90',pairs('PORT5 HAM HAP GND')),
}
# The coordinates are from the EDA front view even for bottom-side components.
points={
 'C16.1':('VBUS','U4.6'),'C12.1':('V5','U2.20'),'C11.1':('V5','U2.20'),
 'C9.1':('H33','U2.13'),'C10.1':('H33','U2.21'),'C13.1':('V33','U3.1'),
 'C25.1':('V5','U8.5'),'C19.1':('PORT5','U6.1'),'C21.1':('PORT5','U6.2'),
 'C22.1':('TYPE5','U6.12'),'R3.2':('PON_N','U2.25'),'R4.1':('H33','U2.21'),
 'R4.2':('RAW_OC_N','U5.3'),'C34.1':('OC_RC','U9.2'),'U9.4':('OC_N','U2.26'),
 'TP5.1':('SYS_FAULT','U4.3'),
}
def pincheck(tree):
    for ref,(part,pins)in expect.items():
        check(tree[ref]['props']['Value']==part,ref+' part')
        for pin,net in pins.items():
            check((tree[ref]['pinInfoMap'][str(pin)]['net']or'-')==net,ref+'.'+str(pin))
    nets=defaultdict(set)
    for ref,obj in tree.items():
        for pin,z in obj['pinInfoMap'].items():nets[z['net']].add(ref+'.'+pin)
    for wire,items in {
        'RAW_OC_N':'R4.2 U5.3 U6.5 Q2.1','OC_RC':'R33.2 R34.2 C34.1 U9.2',
        'OC_DIS':'Q2.3 R34.1','PON_N':'U2.25 R3.2 U5.4','OC_N':'U2.26 U9.4',
        'SYS_FAULT':'U4.3 TP5.1','C3_EN':'C15.1 R5.2 TP4.4 U3.2',
    }.items():check(nets[wire]==set(items.split()),'Extra branch '+wire)
    for ref,(net,target)in points.items():
        check({ref,target}<=nets[net],net+' '+ref)
def boards():
    records=[['版型','测点','网络','安装面','顶视X_mm','顶视Y_mm','比较引脚','两盘直线距离_mm','最近同件地脚']]
    for variant in 'CS':
        loc={z['位号']+'.'+z['引脚']:z for z in rows(HOME/'电路'/variant/'网表.csv')}
        pts={k:(float(z['X']),float(z['Y']))for k,z in loc.items()}
        for rev in ('R5','G4'):
            name='SG12L-'+('S-'if variant=='S'else'')+'project'+rev
            board=HOME/'制板'/variant/name
            docs=HOME/'核验'/variant/'native'/name/'reopen'
            receipt=json.loads(read(docs/'publication.json'))
            for fn in ('Netlist.net','Gerber.zip'):
                f=board/fn
                check(digest(f)==digest(docs/'export'/fn)==receipt['files'][f.relative_to(HOME).as_posix()],name+' '+fn)
            tree={u['props']['Designator']:u for u in json.loads(read(board/'Netlist.net'))['components'].values()}
            pincheck(tree)
            for test,(net,pin)in points.items():
                check(loc[test]['网络']==net==loc[pin]['网络'],test)
            print(name,len(expect),'part values,',sum(len(x[1])for x in expect.values()),'pins, 7 branch sets and probe nets OK')
        for test,(net,pin)in points.items():
            z=loc[test]
            ground=[k for k,r in loc.items()if r['位号']==z['位号']and r['网络']=='GND']
            records.append([variant,test,net,{'T':'顶','B':'底','TB':'贯穿'}[z['层']],z['X'],z['Y'],pin,format(math.dist(pts[test],pts[pin]),'.3f'),min(ground,key=lambda k:math.dist(pts[test],pts[k]))if ground else'另找确认的 GND'])
    emit('近端测点.csv',records)
def dip(series,idx,threshold):
    # Piecewise linear estimate on the 2 us saved samples, not internal adaptive solver time steps.
    width=0.0
    for a,b in zip(series,series[1:]):
        start,end=a[idx],b[idx]
        if max(start,end)<threshold:width+=b[0]-a[0]
        elif min(start,end)<threshold:width+=(b[0]-a[0])*(threshold-min(start,end))/abs(start-end)
    return width*1e3
def waves():
    fp=SIM/'SHA256SUMS.txt'
    hashes={name:h for h,name in (s.split('  ',1)for s in read(fp).splitlines())}
    for f in ['B_foldback.csv','C_fault.csv','D_overlap.csv','D_overlap.csv.gz','E_bias.csv','E_bias.csv.gz']:
        check(digest(SIM/f)==hashes[f],'Input changed '+f)
    a={row['工况']:row for row in rows(SIM/'C_fault.csv')}
    check([float(a[id]['159ms输出/V'])>4.5 for id in ('C4','C5','C6','C7','C8','C9')]==[True,False,True,True,False,False],'Hypothetical latch cases')
    b={row['工况']:row for row in rows(SIM/'B_foldback.csv')}
    check(float(b['B3']['89ms输出/V'])<0.11 and float(b['B4']['89ms输出/V'])>4.5,'Supply startup examples')
    out=[['工况','两口合计_mA','V5最低_V','PORT5最低_V','V33最低_V','V5低于4.50累计_ms','PORT5低于4.50累计_ms','V33低于3.00累计_ms','越下限电源','V33正常但V5越界']]
    alarms=others=ports=0
    for stem,n in [('D_overlap',19),('E_bias',20)]:
        metrics=rows(SIM/(stem+'.csv'));raw=defaultdict(list)
        with gzip.open(SIM/(stem+'.csv.gz'),'rt',encoding='utf-8-sig')as f:
            for z in csv.DictReader(f):
                tm=float(z['time'])
                if 2.9e-3-1e-10<=tm<=8e-3+1e-10:
                    raw[z['case']].append((tm,float(z['v5']),float(z['port']),float(z['v33'])))
        check(len(metrics)==len(raw)==n,'Case count')
        for m in metrics:
            label=m['工况'];series=raw[label]
            check(abs(series[0][0]-0.0029)<1e-9 and abs(series[-1][0]-0.008)<1e-9 and all(abs(y[0]-x[0]-2e-6)<1e-9 for x,y in zip(series,series[1:])),label+' time')
            lows=[float(m[s+'最低/V']) for s in ['V5','PORT5','V33']]
            for i,value in enumerate(lows,1):
                check(abs(min(z[i]for z in series)-value)<0.001,label+' sample check')
            check(all(v5<=5.25 and port<=5.5 and v33<=3.6 for _,v5,port,v33 in series),label+' upper limits')
            under=[name for name,v,t in zip(['V5','PORT5','V33'],lows,[4.5,4.5,3.0]) if v<t]
            durations=[dip(series,i,thr)for i,thr in enumerate([4.5,4.5,3.0],1)]
            v5='V5'in under;only=v5 and 'V33'not in under
            alarms+=v5;others+=only;ports+='PORT5'in under
            out.append([label,int(float(m['外设/mA'])),*[f'{v:.4f}'for v in lows+durations],'/'.join(under)or'无','是'if only else'否'])
    emit('电压越界.csv',out)
    check((alarms,ports,others)==(16,16,14),'Unexpected out-of-range counts')
    print('HSPICE traces, 2.900 to 8.000 ms:',len(out)-1,'cases. V5 low',alarms,'PORT5 low',ports,'V5 low while V33 normal',others)
def timing():
    q=HOME/'固件/qmk/keyboards/shiguang/sg12l'
    u1=fold(q/'sg_link.c');u3=fold(HOME/'固件/ble/src/main.cpp')
    for z in ['if(usb)seen_usb=true;','timer_read32()-boot>=1700','suspended=seen_usb&&usb_device_state_get_configure_state()==USB_DEVICE_STATE_SUSPEND','route(!suspended&&(prefer_ble||(!seen_usb&&warm)))','if(armed||timer_read32()-parked_since>=170)sg_stop_usb()']:
        check(z in u1,z)
    for z in ['millis()<2700||millis()-lastCommand<1200','stopAt=now+70;','esp_deep_sleep_start();','lastCommand=millis();','if(enabled||online()||stopping']:
        check(z in u3,z)
    check('wait_ms(4);'in fold(q/'sg_scan.c')and 'SG_RELEASE_MS=1050'in fold(q/'sg_wire.h'),'suspend timing')
    print('Source guards matched. U1 1700 ms warmup, U3 >= 2700 ms after boot and >= 1200 ms after last command. No device connected.')
    print('R4 10K at H33=3.30 V, RAW=1.80 V: %.1f uA. Assuming 1%% R4 and H33=3.15..3.50 V: %.1f..%.1f uA.'%((3.3-1.8)/10*1000,(3.15-1.8)/10.1*1000,(3.5-1.8)/9.9*1000))
    print('Configured two-external-port board internal suspend allocation: %.1f mA. Not a measured value.'%(12.5-2*2.5))
if __name__=='__main__':
    boards();waves();timing()
