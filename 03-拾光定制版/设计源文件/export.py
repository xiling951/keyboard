"""KiCad 7+ writer. See verify.py for independent checks."""
from board import *
def load():
    data=json.loads((BOARD/'routing.json').read_text())
    assert pins==[{**p,'layers':tuple(p['layers']),'drill':tuple(p['drill']) if isinstance(p['drill'],list) else p['drill']} for p in data['pins']]
    traces[:]=data['traces']; vias[:]=data['vias']
def xy(p):return ' '.join(str(round(i,5)) for i in p)
def side(b):return 'B' if b else 'F'
def style(sz=.95,b=False):
    return f'(effects (font (size {sz} {sz}) (thickness 0.15))'+(' (justify mirror)' if b else '')+')'
def kicad():
    nets={n:k for k,n in enumerate(['']+sorted(bynet))}
    out=['(kicad_pcb (version 20221018) (generator pcbnew)','(general (thickness 1.6))','(paper "A4")','(layers (0 "F.Cu" signal) (31 "B.Cu" signal) (34 "B.Paste" user "B.Paste") (35 "F.Paste" user "F.Paste") (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen") (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user) (48 "B.Fab" user) (49 "F.Fab" user))','(setup (pad_to_mask_clearance 0))']
    add=out.append
    def net(n):return f'(net {nets[n]} "{n}")'
    for n in nets:add(net(n))
    for ref,(val,x,y,b) in footprints.items():
        s=side(b)
        add(f'(footprint "SG:{val}" (layer "{s}.Cu") (at {xy((x,y))})')
        loc={'E':(0,2.6),'K':(-3.5,4.75),'D':(-4.65,0),'H':(0,0),'U':(0,0)}[ref[0]]
        hide='hide' if ref.startswith('H') else ''
        add(f'(fp_text reference "{ref}" (at {xy(loc)}) (layer "{s}.SilkS") {hide} {style(.86,b)})')
        add(f'(fp_text value "{val}" (at 0 0) (layer "{s}.Fab") hide {style(.8,b)})')
        for p in pins:
            if p['ref']!=ref:continue
            d=p['drill']
            kind='np_thru_hole' if not p['id'] else ('thru_hole' if d else 'smd')
            shape='rect' if p['rect'] else 'circle'
            drill='' if d==None else ('(drill oval '+xy(d)+')' if isinstance(d,tuple) else f'(drill {d})')
            layers='"*.Cu" "*.Mask"' if d else f'"{s}.Cu" "{s}.Paste" "{s}.Mask"'
            conn=net(p['net']) if p['net'] else ''
            add(f'(pad "{p["id"]}" {kind} {shape} (at {xy((p["x"]-x,p["y"]-y))}) (size {p["w"]} {p["h"]}) {drill} (layers {layers}) {conn})')
        add(')')
    add(f'(gr_rect (start 0 0) (end {W} {H}) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts"))')
    for b,a,z in legend:add(f'(gr_line (start {xy(a)}) (end {xy(z)}) (stroke (width 0.13) (type default)) (layer "{side(b)}.SilkS"))')
    for text,x,y,b,sz in [('SHIGUANG',68,11,0,1.35),('12 + 4    REV A',68,14.5,0,.88),('< USB     PICO  RP2040',19,13,1,1.1),('D1-D16   STRIPE = K',64,12,1,.85),('1',1.7,19.8,0,.85)]:
        add(f'(gr_text "{text}" (at {x} {y}) (layer "{side(b)}.SilkS") {style(sz,b)})')
    for n,l,a,b in traces:add(f'(segment (start {xy(a)}) (end {xy(b)}) (width {TW}) (layer "{side(l)}.Cu") (net {nets[n]}))')
    for n,pos in vias:add(f'(via (at {xy(pos)}) (size {VIA}) (drill 0.3) (layers "F.Cu" "B.Cu") (net {nets[n]}))')
    add(')')
    (BOARD/'SG12.kicad_pcb').write_text('\n'.join(out),encoding='utf8')
    with (BOARD/'接线与焊盘.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['位号','焊盘','网络','对应 Pico GPIO','X mm','Y mm','安装'])
        for p in pins:
            if p['id']:w.writerow([p['ref'],p['id'],p['net'] or 'NC',('GP'+str(ctrl[p['net']])) if p['net'] in ctrl else '',p['x'],p['y'],'底面贴片' if p['layers']==(1,) else '顶面插件'])
if __name__=='__main__':load();kicad()

