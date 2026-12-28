"""Render the generated EasyEDA drawing directly from its LIB/W/P/T/N/O records."""
from pathlib import Path
from html import escape
import json
D=Path(__file__).resolve().parent
doc=json.loads((D/'SG12B-SCH.json').read_text('utf-8-sig'))
sheet=doc['schematics'][0]['dataStr']
out=['<svg xmlns="http://www.w3.org/2000/svg" width="2260" height="1660" viewBox="0 0 2260 1660">',
     '<title>拾光 SG12B · 单页连接参考原理图</title>',
     '<desc>按标准版 EDA 源文件的实际引脚、导线和网络名渲染。图中同名网络相连。</desc>',
     '<rect width="2260" height="1660" fill="white"/>',
     '<g font-family="Arial, Microsoft YaHei, sans-serif" stroke-linejoin="round" stroke-linecap="round">']
def show(x,y,txt,color,size,anchor='start',weight='normal'):
    size=round(float((size or '7pt').replace('pt',''))*4/3,2)
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight or "normal"}" text-anchor="{anchor}">{escape(txt)}</text>')
def emit(s):
    f=s.split('~');tag=f[0]
    if tag=='LIB':
        bits=s.split('#@$')[1:];ref=next(k.split('~')[12] for k in bits if k.startswith('T~P~'))
        out.append(f'<g id="{ref}"><title>{ref}</title>')
        for q in bits:emit(q)
        out.append('</g>')
    elif tag=='T' and f[13]=='1':
        show(f[2],f[3],f[12],f[5],f[7],f[14],f[8])
    elif tag=='R':
        out.append(f'<rect x="{f[1]}" y="{f[2]}" width="{f[5]}" height="{f[6]}" fill="{f[10]}" stroke="{f[7]}" stroke-width="{f[8]}"/>')
    elif tag=='C':
        out.append(f'<circle cx="{f[1]}" cy="{f[2]}" r="{f[3]}" fill="{f[7]}" stroke="{f[4]}" stroke-width="{f[5]}"/>')
    elif tag in ('W','PL'):
        out.append(f'<polyline points="{f[1]}" fill="{f[5]}" stroke="{f[2]}" stroke-width="{f[3]}"/>')
    elif tag=='P':
        p=s.split('^^')
        path,color=p[2].split('~')
        out.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.3"/>')
        for a in p[3:5]:
            z=a.split('~')
            if z[0]=='1':show(z[1],z[2],z[4],color,z[7],z[5])
    elif tag=='N':
        show(f[8],f[9],f[5],f[4],f[11],f[7])
    elif tag=='O':
        out.append(f'<path d="{f[4]}" fill="none" stroke="{f[5]}" stroke-width="1.8"/>')
    else:raise ValueError(tag)
for q in sheet['shape']:emit(q)
out.append('</g></svg>')
(D/'SG12B-SCH.svg').write_text('\n'.join(out),encoding='utf8')
