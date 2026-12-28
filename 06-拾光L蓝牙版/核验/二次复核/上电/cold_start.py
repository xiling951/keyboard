"""Independent static check. All generated files stay beside this script."""
import csv,json,math,hashlib,re,struct,sys
from pathlib import Path
if not __debug__:raise SystemExit("Run Python without -O")
home=Path(__file__).resolve().parent
p=home.parents[3]/'06-拾光L蓝牙版'
assert p.is_dir(),p
def read(q):return q.read_text(encoding='utf-8-sig')
def digest(q):return hashlib.sha256(q.read_bytes()).hexdigest()
def load(q):return json.loads(read(q))
s=load(p/'电路/C/layout.json')
print('Board',s['stamp']['text'])
design=p/'核验/C/native/SG12L-projectG4/reopen'
report=load(design/'CAM.json')
assert report['gerber_sha256']==digest(design/'export/Gerber.zip')=='caed7f7cec848eb06b56a2de1f0b56b88b75450ac56e18c6f98b7fb909b28718'
assert report['layout_sha256']==digest(p/'电路/C/layout.json')
assert not report['opens'] and not report['shorts'] and not report['floating']
data=load(design/'export/Netlist.net')['components']
nets={q['props']['Designator']:{k:pin.get('net')or'-' for k,pin in q['pinInfoMap'].items()}for q in data.values()}
for pad in s['pads']:
    if pad['plated']:assert nets[pad['ref']][pad['pin']]==(pad['net'] or '-'),pad
print('Export netlist SHA256',digest(design/'export/Netlist.net'))
print('Exported netlist, plated pads and 4-layer CAM digest cross-check passed.')
allpins={
'U1':'V33 - - - - - NRST GND V33 ROW0 ROW1 ROW2 ROW3 - - - PIX - E1A E1B E2A E2B GND V33 E3A E3B E4A E4B - BLE_RX BLE_TX HKM HKP SWDIO GND V33 SWCLK - - COL0 COL1 COL2 COL3 BOOT ENC_12 ENC_34 GND V33',
'U2':'GND XO XI HCM HCP HAM HAP HDM HDP HKM HKP GND H33 - HUM HUP - - GND V5 H33 - - - PON_N OC_N - GND',
'Y1':'XI GND XO GND','R3':'H33 PON_N','R4':'H33 RAW_OC_N',
'U3':'V33 C3_EN BLE_RX BLE_TX - - C3_IO8 C3_BOOT GND - C3_RX0 C3_TX0 C3_DM C3_DP - C3_IO2 - - GND',
'R5':'V33 C3_EN','C15':'C3_EN GND','R6':'C3_IO8 V33','R7':'C3_BOOT V33','R8':'C3_IO2 V33','R29':'HDM C3_DM','R30':'HDP C3_DP',
'TP1':'V33 SWDIO SWCLK NRST GND','TP2':'V33 BOOT','TP4':'GND C3_RX0 C3_TX0 C3_EN C3_BOOT V33','TP5':'SYS_FAULT',
'R1':'BOOT GND','R2':'NRST V33','C8':'NRST GND',
'R9':'CCU1 GND','R10':'CCU2 GND',
'TVS1':'HUP GND HUM HUM VBUS HUP','TVS2':'HCM GND HCP HCP TYPE5 HCM','TVS3':'HAM GND HAP HAP PORT5 HAM',
'U4':'V5 GND SYS_FAULT SYS_EN SYS_LIM VBUS','R11':'SYS_LIM GND','R12':'VBUS START',
'R31':'VBUS SYS_EN','R32':'GND START','C17':'START GND','Q1':'START GND SYS_EN',
'U5':'PORT5 GND RAW_OC_N PON_N EXT_LIM V5','R13':'EXT_LIM GND','R34':'OC_DIS OC_RC',
'Q2':'RAW_OC_N GND OC_DIS','C34':'OC_RC GND','R33':'H33 OC_RC','U9':'- OC_RC GND OC_N H33',
'U6':'PORT5 PORT5 GND PORT5 RAW_OC_N - - IREF CCC1 GND CCC2 TYPE5 GND','R14':'IREF GND',
'U7':'V5 GND V5 - V33','U8':'GND PIX GND PX5 V5',
'C9':'H33 GND','C10':'H33 GND','C11':'V5 GND','C12':'V5 GND',
'C16':'VBUS GND','C19':'PORT5 GND','C20':'PORT5 GND','C32':'PORT5 GND','C33':'PORT5 GND',
'C21':'PORT5 GND','C22':'TYPE5 GND','C13':'V33 GND','C36':'V33 GND','C37':'V33 GND',
}
for k,expect in allpins.items():
    assert nets[k]=={str(i+1):n for i,n in enumerate(expect.split())},(k,nets[k])
for k,expected in {
      'J1':'GND VBUS - CCU1 HUM HUP HUM HUP - CCU2 VBUS GND GND GND GND GND',
      'J2':'GND TYPE5 - CCC1 HCM HCP HCM HCP - CCC2 TYPE5 GND GND GND GND GND'}.items():
    names='A1B12 A4B9 B8 A5 B7 A6 A7 B6 A8 B5 A9B4 A12B1 SH1 SH2 SH3 SH4'
    assert dict(zip(names.split(),expected.split()))==nets[k],nets[k]
assert nets['J3']==dict(zip('1 2 3 4 SH1 SH2'.split(),'PORT5 HAM HAP GND GND GND'.split()))
print('Fixed independent pin expectations:',len(allpins)+3,'components,',sum(len(nets[k])for k in list(allpins)+['J1','J2','J3']),'logical pins.')
for val,keys in [('CH217A','U4 U5'),('TPS25821DSSR','U6'),('CH334U','U2'),('12MHz-CL12','Y1'),('2N7002','Q1 Q2'),
   ('5K1','R9 R10'),('120K 1%','R11'),('249K 1%','R13'),('100K 0.5%','R14'),
   ('47K','R12 R31 R33'),('470K','R32'),('10K','R1 R2 R3 R4 R5 R6 R7 R8'),('22R 1%','R29 R30'),
   ('1u','C15 C34'),('470n','C17'),('100u/10V','C19 C20 C32 C33')]:
    for k in keys.split():assert s['parts'][k]['value']==val and not s['parts'][k]['dnp'],(k,s['parts'][k])
checks=[['J1','J2','上行D+','上行D−','下行D+','下行D−','上行CC','下行CC']]
for i in 'AB':
    for j in 'AB':
        n=[nets[k][pin+str(t)]for k,pin in [('J1',i),('J2',j)]for t in (6,7)]
        assert n==[nets['U2'][q]for q in ('16','15','5','4')]
        cc=[nets['J1'][i+'5'],nets['J2'][j+'5']]
        assert cc==[nets['R9'if i=='A'else'R10']['1'],nets['U6']['9'if j=='A'else'11']]
        checks.append([i,j,*n,*cc])
with (home/'cc.csv').open('w',encoding='utf-8-sig',newline='')as file:csv.writer(file).writerows(checks)
for n in ('XI','XO','CCU1','CCU2','CCC1','CCC2'):
    tracks=[t for t in s['tracks'] if t[0]==n]
    vias=sum(x[0]==n for x in s['vias'])
    if n in ('XI','XO'):assert vias==0 and all(t[1]==1 for t in tracks)
    print(n,'length mm',round(sum(math.dist(t[3:5],t[5:7]) for t in tracks),4),'vias',vias)
f=p/'固件';a=f/'qmk/keyboards/shiguang/sg12l'
u1=(f/'bin/SG12L-U1-0x08000000.bin').read_bytes()
u3=(f/'bin/SG12L-U3-full-0x000000.bin').read_bytes()
app=(f/'bin/SG12L-U3-app-0x010000.bin').read_bytes()
sp,pc=struct.unpack_from('<2I',u1)
assert 0x20000000<sp<=0x20004000 and 0x08000000<pc<0x08000000+len(u1) and pc&1
assert len(u1)<=128*1024-4096 and u3[:1]==app[:1]==b'\xe9'
assert u3[0x10000:0x10000+len(app)]==app and len(u3)<4*1024*1024
assert u3[0x8000:0x8002]==b'\xaaP'
print(f'U1 SP={sp:#010x}, reset={pc:#010x}, bytes={len(u1)}, U3 app={len(app)}, merged={len(u3)}')
for k,expressions in {
  'config.h':['UART_TX_PIN A9','UART_RX_PIN A10','WS2812_DI_PIN A7','WS2812_TRST_US 340'],
  'mcuconf.h':['STM32_HSI48_ENABLED TRUE','STM32_SW STM32_SW_HSI48','STM32_USBSW STM32_USBSW_HSI48'],
  'sg_scan.c':['RCC_APB1ENR_CRSEN','CRS_CR_AUTOTRIMEN | CRS_CR_CEN'],
  'sg_link.c':['uart_init(115200)','timer_read32()-boot>=1700','if(!radio&&armed&&!waiting)return',
  'if(!radio||warm)pump()','USB_DEVICE_STATE_SUSPEND','prefer_ble||(!seen_usb && warm)'],
  'sg_color.c':['sg_radio_selected()?96:144','sg_power_ready()'],
}.items():
    text=read(a/k)
    for e in expressions:assert e in text,(e,k)
ble=read(f/'ble/src/main.cpp')
for e in ['Serial1.begin(115200,SERIAL_8N1,4,5)','usb_serial_jtag_ll_enable_pad(false)','millis()<2700','1ULL<<4,ESP_GPIO_WAKEUP_GPIO_LOW','esp_deep_sleep_start()']:assert e in ble
assert load(a/'keyboard.json')['usb']['max_power']==100
print('Firmware vectors and source startup selections passed.')
for v in [4.75,5,5.25]:
    tau=.470/(1/47+1/470);end=v*470/(470+47)
    print('Gate time ms at VBUS',v,'V for Vg=1.0,2.5',*[round(-tau*math.log(1-g/end),4)for g in (1.,2.5)])
print('Replug gate ideal 4.55 to 1.0 V with R32 only, ms',round(470*.47*math.log(4.55),3))
print('Fault filter time ms for 3.0V supply, VT+=1.50/1.87V, zero initial voltage',*[round(-47*math.log(1-v/3),3)for v in (1.5,1.87)])
print('U4 U5 nominal mA',*[round(60000/r,3)for r in (120,249)])
print('U6 open drain maximum nominal pull current mA',round(3.3/10,3))
print('Budget sensitivity only. U1 44.07, Hub 85, other 10 mA, residual for C3 plus loads at 500 mA:')
for desc,k in [('holdoff',0),('usb',6),('usb+ble',4),('no host',10)]:
    rgb=24*36*k/255
    margin=500-(44.07+85+10+rgb)
    print(desc,'LED mA',round(rgb,3),'at external 0/100/200 mA',*[round(margin-load,2)for load in (0,100,200)])
print('Static checks complete. No electrical or USB measurements.')
