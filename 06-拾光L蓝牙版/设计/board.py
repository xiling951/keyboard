"""SG12L netlist, placement and reference routing. No dependency on online part identifiers."""
from footprints import *
import csv
for i,x,y in holes:
    r=comp('H'+str(i),'M2','NPTH-M2',x,y,0)
    np(r,0,0,2.3)
for i,(x,y)in enumerate(keys,1):
    if COMPACT and i%4==1:continue
    mx(i,x,y)
for i,(x,y,d)in enumerate(knobs,1):ec11(i,x,y)
# A single diode per switch. Cathode (bar), pin 1 goes to row. Pins 13..16 are the encoder switches.
for i,(x,y)in enumerate(keys,1):
    if COMPACT and i%4==1:
        x=28.4;y+=-7.0
    else:x-=4.6;y-=4.98
    chip('D'+str(i),'1N4148WS',x,y,'ROW'+str((i-1)//4),'SW'+str(i),1,0,'SOD323')
for i,(x,y,a)in enumerate([(91.25,1.4,180),(115.25,1.4,180),(103.2,33.2,180),(109.22,69.29,180)],13):
    chip('D'+str(i),'1N4148WS',x,y,'ROW3','SW'+str(i),1,a,'SOD323')
# PA9/PA10 are USART1 TX and RX. SPI1 on PA7. SWD kept even during keyboard operation.
stm(83.55,31.7,[
 'V33','','','','','','NRST','GND','V33','ROW0','ROW1','ROW2',
 'ROW3','','','','PIX','', 'E1A','E1B','E2A','E2B','GND','V33',
 'E3A','E3B','E4A','E4B','','BLE_RX','BLE_TX','HKM','HKP','SWDIO','GND','V33',
 'SWCLK','','','COL0','COL1','COL2','COL3','BOOT','ENC_12','ENC_34','GND','V33'])
# VDD, VDDA & VBAT bypass on both faces around U1.
cap(1,'100n',79.77,37.75)
cap(2,'100n',77.40,30.88,'V33',0,90)
cap(3,'100n',86.30,25.43)
cap(4,'100n',89.73,35.02,'V33',1,270)
cap(5,'100n',82.88,37.77)
cap(6,'1u',77.40,34.17,'V33',1,270)
cap(7,'4u7',86.10,37.80)
cap(8,'100n',79.15,31.5,'NRST',0,90)
res(1,'10K',79.25,40.0,'BOOT','GND',0)
res(2,'10K',78.75,34.5,'NRST','V33',0,90)
test('TP1','SWD',84,40.1,1,['V33','SWDIO','SWCLK','NRST','GND'],1.50)
test('TP2','STM-DFU',81.6,42.65,1,['V33','BOOT'],1.5)
# CH334U, 12 MHz, no external load capacitors. Pins 13,21 share H33 only.
two_rows('U2','CH334U','QSOP28-150',102,21.9,1,90,2.75,.635,1.52,.32,(6.16,8.92,1.75),
 ['GND','XO','XI','HCM','HCP','HAM','HAP','HDM','HDP','HKM','HKP','GND','H33','',
  'HUM','HUP','','','GND','V5','H33','','','','PON_N','OC_N','','GND'])
r=comp('Y1','12MHz-CL12','3225-4',109.9,23.52,1,0,(3.28,2.6,.95))
for i,(n,u,v) in enumerate([('XI',-1.08,.86),('GND',1.08,.86),('XO',1.08,-.86),('GND',-1.08,-.86)],1):sm(r,i,n,u,v,1.4,1.18)
cap(9,'1u',96.02,25.1,'H33',1,90)
cap(10,'1u',102.6,17.02,'H33')
cap(11,'100n',103.82,15.43,'V5')
cap(12,'10u',106.94,16.36,'V5',1,180,'0805')
res(3,'10K',107.50,19.05,'H33','PON_N',0,90)
res(4,'10K',109.1,19.05,'H33','RAW_OC_N',0,90)
# Route the spare internal downstream port to ESP32-C3 ROM USB Serial/JTAG.
# R29/R30 also provide accessible series isolation points for probing.
res(29,'22R 1%',101.75,64.90,'HDM','C3_DM',0,90)
res(30,'22R 1%',100.25,64.90,'HDP','C3_DP',0,90)
# C3 controller on back. Near edge of inner L. Antenna region excluded on both sides.
c3(97.15,59.95)
cap(13,'10u',94.8,48.69,'V33',1,180,'0805')
# Extra local capacitance near U3, limit transient path inductance without moving into the antenna footprint.
cap(36,'10u',89.85,47.3,'V33',1,0,'0805')
cap(37,'10u',89.85,45.3,'V33',1,0,'0805')
cap(14,'100n',92.2,48.67,'V33',1,90)
cap(15,'1u',97.78,48.67,'C3_EN',1,180)
res(5,'10K',94.74,46.78,'V33','C3_EN')
res(6,'10K',103.55,48.4,'C3_IO8','V33')
res(7,'10K',100.60,48.4,'C3_BOOT','V33')
res(8,'10K',94.78,70.65,'C3_IO2','V33')
test('TP4','C3-UART',112.1,62.7,1,['GND','C3_RX0','C3_TX0','C3_EN','C3_BOOT','V33'],1.50)
# Signal and power interfaces. UP is host, HC and HA are peripheral sockets.
typec('J1',103.25,0,180,'HU','VBUS','CCU1','CCU2')
typec('J2',xr,29.15,270,'HC','TYPE5','CCC1','CCC2')
typea(xr,48.65)
res(9,'5K1',96.78,6.9,'CCU1','GND',1,90)
res(10,'5K1',109.68,6.9,'CCU2','GND',1,90)
for i,(x,y,rot,n,v)in enumerate([(103.25,10.86,90,'HU','VBUS'),(111.96,29.15,0,'HC','TYPE5'),(108.94,42.67,90,'HA','PORT5')],1):
    a,b=(n+'P',n+'M') if i==1 else(n+'M',n+'P')
    sot('TVS'+str(i),'USBLC6-2SC6',x,y,1,rot,[a,'GND',b,b,v,a])
# Input protection and slew control. The second switch limits combined external ports.
sot('U4','CH217A',100.25,11.22,0,90,['V5','GND','SYS_FAULT','SYS_EN','SYS_LIM','VBUS'])
cap(16,'10u',99.85,8.37,'VBUS',0,0,'0805')
res(11,'120K 1%',98.69,14.08,'SYS_LIM','GND',0,0)
# Active-low enable, delayed by a ground-referenced MOSFET gate. No coupling from a falling VBUS to EN#.
res(12,'47K',101.22,2.17,'VBUS','START',0,0)
chip('C17','470n',101.22,4.62,'START','GND',0,180)
def mos(r,x,y,z,rot,gate,drain):
    comp(r,'2N7002','SOT23-3',x,y,z,rot,(2.84,3.06,1.45))
    sm(r,1,gate,-1.23,-.95,1.03,.58)
    sm(r,2,'GND',-1.23,.95,1.03,.58)
    sm(r,3,drain,1.23,0,1.03,.58)
    line(r,-1.7,-1.53,-1.23,-1.53,.2)
mos('Q1',104.67,2.92,0,0,'START','SYS_EN')
res(31,'47K',104.13,5.24,'VBUS','SYS_EN',0,0)
res(32,'470K',101.22,3.405,'GND','START',0,0)
tp('TP5','SYS_FAULT',99.32,10.28,1)
sot('U5','CH217A',115.35,38.17,0,90,['PORT5','GND','RAW_OC_N','PON_N','EXT_LIM','V5'])
res(13,'249K 1%',112.67,40.86,'EXT_LIM','GND',0,90)
cap(18,'10u',118.36,35.57,'V5',0,180,'0805')
cap(19,'100u/10V',119.65,39.2,'PORT5',0,90,'1210')
cap(20,'100u/10V',119.65,44.3,'PORT5',0,90,'1210')
cap(32,'100u/10V',113.0,21.02,'PORT5',0,180,'1210')
cap(33,'100u/10V',112.5,24.40,'PORT5',0,180,'1210')
# Blanking applies only to reporting the shared active-low overcurrent signal to the hub.
# U5 and U6 current limiting remain active throughout capacitor charging and short circuits.
mos('Q2',112.97,9.92,1,0,'RAW_OC_N','OC_DIS')
res(34,'330',112.61,7.18,'OC_DIS','OC_RC')
sot('U9','SN74LVC1G14DBVR',117.27,6.82,1,180,['','OC_RC','GND','OC_N','H33'])
res(33,'47K',112.61,5.47,'H33','OC_RC')
cap(34,'1u',114.65,6.50,'OC_RC',1,90)
cap(35,'100n',117.53,9.35,'H33')
# Type-C DFP announces USB default only. CC controller is powered only with PORT5.
two_rows('U6','TPS25821DSSR','WSON12-DSS',119.45,29.08,0,180,.95,.50,.5,.25,(2.1,3.1,.86),
 ['PORT5','PORT5','GND','PORT5','RAW_OC_N','','','IREF','CCC1','GND','CCC2','TYPE5'])
sm('U6',13,'GND',0,0,1,2.65)
res(14,'100K 0.5%',118.89,26.40,'IREF','GND',0,0)
cap(21,'100n',121.52,30.01,'PORT5',0,90)
cap(22,'4u7',119.14,31.66,'TYPE5',0,180,'0805')
# EC11 contact bias. Each of PB8/PB9 drives at most four 2K4 branches.
# Phase contact nominal current 1.37 mA. Disconnect in USB suspend.
for i,(x,y)in enumerate([(91.25,13.50),(115.25,13.50),(103.25,41.50),(104.9,81.90)]):
    for j,t in enumerate('AB'):
        res(17+i*2+j,'2K4 1%',x+2*j-1,y,'ENC_12'if i<2 else'ENC_34','E'+str(i+1)+t,1,90)
for i in range(4):
    res(25+i,'3K3 1%',77.81+i*1.55,49.5,'COL'+str(i),'V33',0,90)
# LDO. 600 mA peak, continuous supply bounded by the thermal budget.
sot('U7','AP2112K-3.3',84.2,45.68,1,0,['V5','GND','V5','','V33'])
cap(23,'10u',87.18,45.46,'V5',1,90,'0805')
cap(24,'10u',81.08,45.8,'V33',1,90,'0805')
# WS2812B V6, VIH min 0.55Vdd. AHCT gate restores full-swing edges before the chain.
sot('U8','SN74AHCT1G125DBVR',81,21.83,1,0,['GND','PIX','GND','PX5','V5'])
res(15,'330',77.86,21.93,'PX5','DI4',1,90)
res(16,'10K',84.02,21.84,'PIX','GND',1,90)
cap(25,'100n',81.1,18.92,'V5')
# Include all 24 addresses on the source BOM, 12 keys, 4 dial lights, 8 perimeter lights.
order=[4,3,2,6,7,8,12,11,10,9,5,1]+list(range(13,25))
positions={i:(x,y-5.08,0,180 if i in [4,3,2,12,11,10]else 0)for i,(x,y)in enumerate(keys,1)}
positions.update({
 13:(max(7.65,x0+2.57),1.64,1,180),14:(41.15,1.65,1,180),15:(73.7,1.65,1,180),
 16:(94.34,38.0,0,0),17:(112.16,38.0,0,90),18:(120.64,68.35,1,90),
 19:(113.90,78.4,0,180),20:(95.90,78.4,0,180),21:(89.2,81.95,1,270),
 22:(82.1,49.35,1,0),23:(54.5,55.78,1,0),24:(max(21.3,x0+19),52.68,0,0)})
for idx,i in enumerate(order):
    if COMPACT and i in [1,5,9]:continue
    led(i,*positions[i],'DI'+str(i),'DI'+str(order[idx+1]) if idx<23 else 'PIX_EXT')
for i,(x,y,z)in enumerate([(35.98,5.35,1),(55.2,25.6,1),(64.1,40.81,1),(91.8,41,0),(115.9,74.6,1),(42.8,55.64,1)],26):cap(i,'100n',x,y,'V5',z)
test('J4','RGB-OUT',max(14.5,x0+10),55.50,0,['V5','PIX_EXT','GND'],2.54)
if COMPACT:
    test('J5','LEFT-SW',23.91,28.5,1,['SW1','SW5','SW9','COL0'],1.50,270)
    test('J6','LEFT-RGB',24,43.86,1,['GND','V5','DI9','DI13'],1.5,270)
def export():
    print(NAME,len(parts),'components,',len(pads),'pads,',len(bynet()),'nets')
    print('nets with 1 contact:',[n for n,l in bynet().items()if len(l)<2])
    save(OUT/'placement.json')
    (OUT/'io.json').write_text(json.dumps(dict(stm=[p['net'] for p in pads if p['ref']=='U1'],pixel_order=order,led=positions),indent=2),encoding='utf-8')
    for path,head,content in [('网表',['网络','位号','引脚','X','Y','层'],[[n,p['ref'],p['pin'],p['x'],p['y'],['T','B','TB'][p['z']]] for n,l in bynet().items()for p in l]),('位号',['位号','品名','封装','X','Y','面','顺时针','装配备注'],[[r,t['value'],t['pkg'],t['x'],t['y'],['正','背'][t['side']],t['rot'],t['note']] for r,t in parts.items()])]:
        with (OUT/(path+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.writer(f);w.writerow(head);w.writerows(content)
if __name__=='__main__':
    export()
    from placement import check
    failures=check(scene())
    if failures:print(*failures[:45],sep='\n')
    assert not failures,len(failures)

