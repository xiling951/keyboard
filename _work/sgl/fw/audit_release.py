"""Summarise actual build and test logs, retaining only relevant lines. Local packaging utility."""
import json,re,hashlib
from pathlib import Path
work=Path(__file__).resolve().parent
project=work.parents[2]/'06-拾光L蓝牙版'
root=project/'固件'
q=Path('C:/sgl12_tools/tools/qmk')
d=Path('C:/sgl12_c3/project')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def log(p):
    raw=(work/(p+'.log')).read_bytes()
    return raw.decode('utf-16' if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig').replace('\r\n','\n').strip()
def pick(p,pattern):
    lines=[s for s in log(p).splitlines() if re.search(pattern,s)]
    return '\n'.join(s.replace('[OK]1','[OK]').rstrip() for s in lines)
qmk=root/'qmk'/'keyboards'/'shiguang'/'sg12l'
for p in qmk.rglob("*"):
    if p.is_file():assert sha(p)==sha(q/p.relative_to(root/'qmk')),p
for p in (root/'ble'/'src').glob('*'):
    if p.is_file():assert sha(p)==sha(d/'src'/p.name),p
assert sha(q/'shiguang_sg12l_via.bin')==sha(root/'bin'/'SG12L-U1-0x08000000.bin')
assert sha(d/'platformio.ini')==sha(root/'ble'/'platformio.ini')
assert sha(qmk/'sg_wire.h')==sha(d.parent/'qmk'/'keyboards'/'shiguang'/'sg12l'/'sg_wire.h')
for p in (root/'bin').glob('SG12L-U3*'):assert sha(p)==sha(d/'.pio'/'build'/'sg12l_c3'/p.name)
assert '[SUCCESS]' in log('e') and 'Linking:' in log('q') and 'Copying shiguang_sg12l_via.bin' in log('q')
assert log('host').count('PASS')==18 and log('check').count('PASS')==10 and log('board').count('PASS')==2
assert log('routed_board').count('PASS')==2 and log('rail').count('PASS')==4
assert log('layout').count('PASS')==3 and log('via').count('PASS')==1
assert log('repro').endswith('REPRODUCED - all macro IDs select slot 0')
rev=json.loads((project/'设计'/'requirements.json').read_text('utf8'))['revision']
materials=[]
for v in ('C','S'):
    for name in ('placement.json','layout.json','io.json'):
        p=project/'电路'/v/name
        if name=='layout.json':assert json.loads(p.read_text('utf8'))['stamp']['text'].endswith(' '+rev)
        materials.append(f"{sha(p)}  {v}/{name}")
records=[
    f'SG12L {rev} · 双端固件离线核验',
    '构建和主机测试均使用所附项目源码。日志摘录去除了机器路径和重复编译输出。未连接硬件。\n'
    'PASS 为自动断言通过。MODEL 为指定假设下的计算。CHECK 为须进一步判断或实测的项目。',
    '1. U1 · QMK 0.29.0 · 最终构建返回 0\n'+pick('q',r'arm-none-eabi-gcc|Linking:|Copying shiguang_sg12l_via.bin')+'\n'+pick('size',r'^\.(mstack|pstack|vectors|text|rodata|ARM.exidx|data|bss|heap)\s'),
    '2. U3 · PlatformIO 6.2.0 · 最终构建返回 0\n'+pick('e',r'^PLATFORM:|^HARDWARE:|^ - framework|^ - tool|NimBLE-Arduino|^RAM:|^Flash:|SUCCESS')+'\n'+log('esp-verify'),
    '3. 交付镜像、引脚和 HID 报告\n'+log('check'),
    '4. 上游宏游标问题最小复现 · 预期在原始版本复现\n'+log('repro'),
    '5. 主机模拟与双端联调 · 无真实外设或无线电\n'+log('host'),
    '6. VIA 结构及应用解析 · 上游校验库提示与 Node 实验性提示未列入\n'+log('via')+'\n'+log('layout'),
    '7. 两版布局、引脚及几何方向\n'+log('board')+'\n'+log('routed_board'),
    '8. 代表性正电源路径与天线 · 35 µm 铜厚估算，不含负极、过孔和开关损耗\n'+log('rail'),
    '9. 电流、折返充电、时序和 LED 平均电流敏感性演算\n'+log('power'),
    '10. 本轮读取的板级文件 SHA-256\n'+'\n'.join(materials),
    '11. 实板未验证项目\nROM 下载、USB 和浏览器实际枚举、蓝牙空口、VIA 写后掉电保持、深睡和 STOP 恢复、接口负载、静电与浪涌、天线、接插件实物适配。'
]
(root/'tests'/'验证日志.txt').write_text('\n\n'.join(records)+'\n',encoding='utf8')
sums=root/'SHA256SUMS.txt'
files=[p for p in sorted(root.rglob('*')) if p.is_file() and p!=sums]
sums.write_text(''.join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files),encoding="utf8")
for p in root.glob("*.md"):
    for link in re.findall(r'\]\(([^)]+)\)',p.read_text('utf8')):
        if link.startswith(('http://','https://','#')):continue
        assert (root/link).is_file(),(p,link)
for row in sums.read_text('utf8').splitlines():
    h,rel=row.split('  ',1)
    assert h==sha(root/rel)
print(rev, len(files),'digests verified. All local Markdown links resolve. All staged sources and binaries match.')
