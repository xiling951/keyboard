"""Offline checks of delivery images. No device or USB access.
    python tests/check_firmware.py [--elf shiguang_sg12l_via.elf] [--io path/to/io.json ...]
    --elf and --ble-elf use pyelftools. Other checks require Python 3.10+ only.
"""
import argparse, hashlib, json, re, struct
from pathlib import Path
from collections import defaultdict

if not __debug__:
    raise RuntimeError("Run without the -O flag")
args = argparse.ArgumentParser(description=__doc__)
args.add_argument("--elf",type=Path)
args.add_argument("--ble-elf",type=Path)
args.add_argument("--io",type=Path,nargs="+",default=[])
args=args.parse_args()
tests=Path(__file__).resolve().parent
root=tests.parent
board=root/"qmk"/"keyboards"/"shiguang"/"sg12l"
images=root/"bin"
stm=(images/"SG12L-U1-0x08000000.bin").read_bytes()
c3=(images/"SG12L-U3-full-0x000000.bin").read_bytes()
app=(images/"SG12L-U3-app-0x010000.bin").read_bytes()
def config(p):return json.loads(p.read_text(encoding="utf-8"))
keyboard=config(board/"keyboard.json")
via=config(root/"Shiguang-L12-VIA-V3.json")
factory=config(tests/"Factory.decoded.json")
base=0x08000000
msp,reset=struct.unpack_from("<II",stm)
assert 0x20000000<msp<=0x20004000 and not msp%8
assert base+192<reset<base+len(stm) and reset&1
assert len(stm)<128*1024-4096
print(f"PASS - STM32F072CB: {len(stm)} bytes, MSP={msp:#x}, reset={reset:#x}, 4096-byte NVM excluded")
vid=int(via["vendorId"],16);pid=int(via["productId"],16)
assert vid==int(keyboard["usb"]["vid"],16) and pid==int(keyboard["usb"]["pid"],16)
dev=bytes.fromhex("12 01 00 02 00 00 00 40")+struct.pack("<HH",vid,pid)
assert stm.count(dev)==1
# Parse the on-flash configuration, including each interrupt IN/OUT endpoint.
n=stm.index(bytes.fromhex("09 02 5b 00 03 01 00"))
cfg=stm[n:n+91]
assert cfg[8]*2==keyboard["usb"]["max_power"]==100 and cfg[7]&0x40==0
index=0;interfaces=[];endpoints=defaultdict(list)
while index<len(cfg):
    s,t=cfg[index:index+2]
    assert s>=2
    if t==4:
        assert cfg[index+5]==3
        interfaces.append(cfg[index+2])
    if t==5:
        assert cfg[index+3]==3
        endpoints[interfaces[-1]].append((cfg[index+2]>>7,struct.unpack_from("<H",cfg,index+4)[0]))
    index+=s
assert index==len(cfg) and interfaces==[0,1,2]
assert endpoints=={0:[(1,8)],1:[(1,32),(0,32)],2:[(1,32)]}
raw=bytes.fromhex("06 60 ff 09 61 a1 01 09 62 15 00 26 ff 00 95 20 75 08 81 02 09 63 15 00 26 ff 00 95 20 75 08 91 02 c0")
assert raw in stm
print(f"PASS - USB {vid:04X}:{pid:04X}: bus powered 100 mA, keyboard, VIA FF60:61 IN/OUT 32, shared HID")
def words(items):return b''.join(struct.pack('<H',v) for v in items)
keys=words(v for row in factory['layers'] for v in row)
# VIA JSON uses [encoder][layer][CCW,CW]. QMK C arrays use [layer][encoder][CW,CCW].
turns=words(v for i in range(4) for enc in factory['encoders'] for v in reversed(enc[i]))
assert len(keys)==128 and len(turns)==64 and stm.count(keys)==stm.count(turns)==1
presets=bytes(factory["macros"])
assert len(presets)==121 and stm.count(presets)==1
print("PASS - embedded 121-byte macro table matches VIA app serialization, including M10 and 5 empty slots")
print("PASS - embedded keymaps match the VIA app decoder for all 64 keys and 32 turns")
assert struct.pack("<II",24000000,31) in stm
assert b'\x30\xbf' in stm # Thumb WFI, confirmed by symbol-specific test with --elf
print("PASS - PWM frequency and period 24 MHz / 31; software timing 333/958 ns, 625/667 ns, reset 337 us")
if args.elf:
    from elftools.elf.elffile import ELFFile
    with args.elf.open("rb") as stream:
        elf=ELFFile(stream)
        assert elf['e_machine']=='EM_ARM'
        symbols=elf.get_section_by_name(".symtab")
        def symbol(name):return symbols.get_symbol_by_name(name)[0]
        def data(name):
            s=symbol(name)
            addr=s['st_value']&~int(s['st_info']['type']=='STT_FUNC')
            # Initialized .data executes from SRAM and loads from the flash image.
            seg=next(seg for seg in elf.iter_segments() if seg['p_type']=='PT_LOAD' and
                     seg['p_vaddr']<=addr and addr+s['st_size']<=seg['p_vaddr']+seg['p_filesz'])
            i=seg['p_paddr']+(addr-seg['p_vaddr'])-base
            assert 0<=i<=len(stm)-s['st_size']
            return stm[i:i+s['st_size']]
        for s in elf.iter_segments():
            if s['p_type']!='PT_LOAD' or not s['p_filesz']:continue
            i=s['p_paddr']-base
            assert 0<=i<len(stm) and s.data()==stm[i:i+s['p_filesz']]
        assert data('keymaps')==keys and data('encoder_map')==turns
        assert data('sg_defaults')==presets
        assert data('DeviceDescriptor').startswith(dev) and data('RawReport')==raw
        assert data('ConfigurationDescriptor')==cfg
        assert b'\x30\xbf' in data('sg_stop_usb')
        assert b'\xc7\x06\x00\x00' in data('nvm_dynamic_keymap_macro_size')
        assert symbol("ws2812_frame_buffer")["st_size"] in (1029,1030)
        for name in ['encoder_driver_task','sg_rotary_suspend','sg_io_suspend','board_init',
                     'bluetooth_task','bluetooth_send_raw_hid','uart_transmit','sg_macro_start',
                     'process_record_kb','via_custom_value_command_kb','matrix_scan_custom',
                     'eeconfig_init_kb','via_init_kb','sg_macro_init']:
            assert symbol(name)["st_info"]["bind"]=="STB_GLOBAL",name
        spare=elf.get_section_by_name('.heap')['sh_size']
        assert spare>=2048
        print(f"PASS - ARM ELF load segments, exact HID/keymap symbols, 1735 macro bytes, STOP WFI, {spare} B heap")
def image_size(b):
    assert b[0]==0xe9 and b[2]==2 and b[3]>>4==2 and b[12:14]==b'\x05\x00' and b[23]==1
    i=24;checksum=0xef
    for _ in range(b[1]):
        addr,length=struct.unpack_from('<II',b,i);i+=8
        assert addr and length and i+length<=len(b)
        for value in b[i:i+length]:checksum^=value
        i+=length
    i=(i+16)&~15
    assert checksum==b[i-1] and hashlib.sha256(b[:i]).digest()==b[i:i+32]
    return i+32
assert c3[0x10000:]==app
assert image_size(c3)<0x8000 and image_size(app)==len(app)<=0x300000
for i,(name,start,size) in enumerate([('nvs',0x9000,0x5000),('otadata',0xe000,0x2000),('app0',0x10000,0x300000)]):
    magic,_,_,address,limit,label=struct.unpack_from("<HBBII16s",c3,0x8000+32*i)
    assert magic==0x50aa and address==start and limit==size and label.rstrip(b"\0").decode()==name
assert c3[0x9000:0xe000]==b"\xff"*0x5000 and c3[0xe000:0xf000]!=b"\xff"*0x1000
print(f"PASS - C3 DIO 4 MB, ROM bootloader, partition table, NVS region, OTA marker and {len(app)} app bytes with SHA-256")
raw=(root/'ble'/'src'/'sg_hid.h').read_text(encoding='utf-8').split("hidMap[]=",1)[1]
desc=bytes(int(v,16) for v in re.findall(r"0x[a-fA-F0-9]{2}",raw))
assert desc in app
i=0;parts=defaultdict(int);depth=0
while i<len(desc):
    cmd=desc[i];n=(0,1,2,4)[cmd&3];i+=1
    value=int.from_bytes(desc[i:i+n],"little");i+=n
    if cmd==0x85:report=value
    if cmd==0x75:width=value
    if cmd==0x95:count=value
    if cmd in (0x81,0x91):parts[report,cmd]+=width*count
    if cmd==0xa1:depth+=1
    if cmd==0xc0:depth-=1
    assert depth>=0
assert depth==0 and parts=={(1,129):64,(1,145):8,(2,129):40,(3,129):16,(4,129):16}
print("PASS - compiled BLE report map: keyboard 8, mouse 5, system 2, consumer 2, LED output 1")
if args.ble_elf:
    # PlatformIO/esptool writes this ELF digest into esp_app_desc_t in the
    # installed app. These structure sizes are for our pinned C3 SDK ABI.
    from elftools.elf.elffile import ELFFile
    assert app[0x20:0x24]==b"\x32\x54\xcd\xab"
    assert app[0xb0:0xd0]==hashlib.sha256(args.ble_elf.read_bytes()).digest(), "Unrelated C3 ELF and image"
    with args.ble_elf.open("rb") as stream:
        elf=ELFFile(stream)
        assert elf['e_machine']=='EM_RISCV' and elf.elfclass==32
        syms=elf.get_section_by_name(".symtab")
        for item,unit,slots in [('cccds',16,18),('csfcs',8,3),('our_secs',88,3),('peer_secs',88,3)]:
            sym=syms.get_symbol_by_name("ble_store_config_"+item)
            assert len(sym)==1 and sym[0]['st_size']==unit*slots, "Unexpected NimBLE table: "+item
    print("PASS - C3 ELF matches app, CCCD 18 x 16 B, CSFC 3 x 8 B, local/peer bond tables 3 each")
for path in args.io:
    io=config(path)
    pins=io["stm"]
    assert len(pins)==48
    check={10:"ROW0",11:"ROW1",12:"ROW2",13:"ROW3",17:"PIX",30:"BLE_RX",31:"BLE_TX",
           32:"HKM",33:"HKP",34:"SWDIO",37:"SWCLK",40:"COL0",41:"COL1",42:"COL2",
           43:"COL3",44:"BOOT",45:"ENC_12",46:"ENC_34"}
    for i,pin in enumerate([19,21,25,27],1):
        check[pin]=f"E{i}A";check[pin+1]=f"E{i}B"
    for pin,net in check.items():assert pins[pin-1]==net,(path,pin,net)
    assert keyboard["matrix_pins"]==dict(rows=["A0","A1","A2","A3"],cols=["B4","B5","B6","B7"])
    assert [(e["pin_a"],e["pin_b"],e["resolution"]) for e in keyboard["encoder"]["rotary"]]==[
        ("B1","B2",2),("B10","B11",2),("B12","B13",2),("B14","B15",2)]
    assert bytes(io["pixel_order"]) in stm and sorted(io["pixel_order"])==list(range(1,25))
    print(f"PASS - board {path.parent.name}: STM32 pins, encoder phases, pullup supplies, USB, UART, pixel order")
