"""CPython 3.9+. Optional PlatformIO build directory for ELF object consistency."""
from pathlib import Path
import struct, hashlib, json, sys
root=Path(__file__).resolve().parents[1]
out=root/'bin'
app=(out/'shiguang-via-app-0x10000.bin').read_bytes()
full=(out/'shiguang-via-full-0x0.bin').read_bytes()
assert full[0x10000:]==app
for data in [full,app]:
    assert data[0]==0xe9 and struct.unpack_from('<H',data,12)==(9,)
assert full[3]>>4==2   # 4 MiB
part={}
for i in range(0x8000,0x8c00,32):
    magic,kind,sub,addr,size,name,_=struct.unpack_from('<HBBII16sI',full,i)
    if magic!=0x50aa:break
    part[name.split(b'\0')[0].decode()]=(addr,size)
assert part['app0']==(0x10000,0x300000) and part['nvs']==(0x9000,0x5000)
assert len(app)<0x300000
for row in (out/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
    h,name=row.split()
    assert hashlib.sha256((out/name).read_bytes()).hexdigest()==h.lower()
print('PASS - ESP32-S3 image IDs, 4MB flash, offsets, NVS, app partition and SHA-256')
cfg=json.loads((root/'默认键位.json').read_text(encoding='utf8'))
base=struct.pack('<24H',*cfg['keys'][0])
preset=b''.join(struct.pack('<12H',*keys[4:16]) for keys in cfg['keys'][1:])
assert base in app and preset in app
for row in cfg['keys'][1:]:
    assert row[:4]==cfg['keys'][0][:4] and row[16:]==cfg['keys'][0][16:]
print('PASS - default key tables in app agree with the four editor layers')
raw=bytes.fromhex("06 60 ff 09 61 a1 01 15 00 26 ff 00 75 08 95 20 09 62 81 02 09 63 91 02 c0")
assert raw in app
assert b"Shiguang 12+4 VIA" in app
print('PASS - app includes the unnumbered FF60/61 HID descriptor, 32-byte IN/OUT and USB product')
if len(sys.argv)>1:
    from elftools.elf.elffile import ELFFile
    build=Path(sys.argv[1])
    with (build/'firmware.elf').open('rb') as f:
        elf=ELFFile(f)
        symbols=elf.get_section_by_name('.symtab')
        for name in ['usbd_app_driver_get_cb','_Z9handleViaPh','_Z7pollViav']:
            assert any(s.entry['st_value'] for s in (symbols.get_symbol_by_name(name) or [])),name
    print('PASS - ELF links the custom TinyUSB callback, VIA protocol handler and poll loop')
    for f,offset in [('bootloader.bin',0),('partitions.bin',0x8000),('firmware.bin',0x10000)]:
        blob=(build/f).read_bytes()
        assert full[offset:offset+len(blob)]==blob
    with (build/'src/main.cpp.o').open('rb') as f:
        elf=ELFFile(f)
        hid=elf.get_section_by_name('.data._ZL9reportMap').data()
    assert hid in app
    bits={}; i=0
    while i<len(hid):
        prefix=hid[i]; i+=1
        size=[0,1,2,4][prefix&3]
        x=int.from_bytes(hid[i:i+size],'little');i+=size
        if prefix==0x85: idx=x
        if prefix==0x75: length=x
        if prefix==0x95: count=x
        if prefix==0x81: bits[idx]=bits.get(idx,0)+length*count
    assert bits=={1:64,2:16,3:40},bits
    print('PASS - original images match merged offsets and compiled BLE input sizes 8/2/5 bytes')
