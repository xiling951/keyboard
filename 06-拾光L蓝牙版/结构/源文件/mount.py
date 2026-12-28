"""Check EC11 orientation, slot ends and antenna cut against the actual board files."""
from parts import *
from draw import Sheet,INK,PETROL,MUTED,LINE,GOLD,RUST
ORDER=[('D',-2.50,-7),('E',2.50,-7),('A',-2.50,7.50),('C',0,7.50),('B',2.50,7.50),('MP1',-5.50,0),('MP2',5.50,0)]
def chord(W,L,b):
    dy=max(0.,(b-L+W)/2)
    return 2*math.sqrt(max(0.,(W/2)**2-dy**2))
def run():
    lines=[];out=[];types=set()
    def say(s):print(s,flush=True);lines.append(s)
    say('SG12L   /   编码器和模组开口逐脚核验   /   mm')
    say('依据 ALPS EC11E15244G1 图页 2、3。安装面即键帽面，Y 正向朝使用者。')
    say('上沿两脚 D/E，间距 5.00，行距轴心 7.00。下沿三脚 A/C/B，间距 2.50，行距轴心 7.50。')
    say('图示实脚伸出板面 3.50，穿 1.60 板后约 1.90。耳片沿 Y 宽 2.50。厂家未在该页给出所有折弯公差和横向截面。')
    for v,p in P.items():
        say('\n'+v+'    placement.json   '+material_signature(v))
        for j,(x,y,dia)in enumerate(KNOBS,1):
            ref='E'+str(j);e=p['parts'][ref]
            assert e['side']==0 and e['rot']==0
            assert math.dist((x,y),(e['x'],e['y']))<1e-6
            pts={a['pin']:a for a in p['pads'] if a['ref']==ref}
            assert len(pts)==7
            for pin,u,w in ORDER:
                a=pts[pin]
                actual=(a['x']-x,a['y']-y)
                error=math.dist(actual,(u,w))
                assert error<.00001 and a['plated'] and a['z']==2
                assert a['net']=={'A':ref+'A','B':ref+'B','C':'GND','D':'COL'+str(j-1),'E':'SW'+str(12+j),'MP1':'GND','MP2':'GND'}[pin]
                dr=a['drill'];slot=pin.startswith('M')
                if slot:
                    W,L=dr;types.add((W,L))
                    assert 1.5-1e-6<=W<=1.60+1e-6 and L>W
                    assert min((a['w']-W)/2,(a['h']-L)/2)>.25
                    assert chord(W,L,2.50)>.70
                    dims=f'{W:.2f} × {L:.2f}'
                else:
                    assert 1<=dr<=1.10
                    dims=f'Ø{dr:.2f}'
                out.append([v,ref,pin,a['net'],u,w,round(actual[0],4),round(actual[1],4),round(error,5),dims,round(a['w'],3),round(a['h'],3)])
            assert abs(pts['MP2']['x']-pts['MP1']['x']+pts['MP1']['drill'][0]-12.50)<.050001
            assert pts['D']['y']<y<pts['A']['y'] and pts['A']['form']=='rect'
        say('    4 颗共 28 个孔位与网络通过，A 为正视左下方方焊盘。E1～E4 不能反装。')
        b=BOARDS[v]
        r4=Point(*next((x,y)for i,x,y in H[v] if i==4)).distance(b.boundary)-2.14
        assert r4>1.0
        say(f'    H4 塑料底柱边缘投影距板边 {r4:.3f}。')
        ux=next(a for a in p['bodies'] if a[0]=='U3')
        _,side,l,t,r,z,h=ux
        assert side==1
        antenna=box(l,t,l+6,z)
        # Antenna area is a reserved design envelope. The edge may be represented
        # by tessellated arcs in placement.json. Compare the actual polygons.
        leftpads=[rect(a['x'],a['y'],a['w'],a['h']) for a in p['pads'] if a['ref']=='U3' and a['pin'] in ['1','18']]
        assert len(leftpads)==2 and all(b.covers(pad)for pad in leftpads)
        padgap=min(b.boundary.distance(o)for o in leftpads)
        cutarea=antenna.intersection(b).area
        say(f'    U3 按 X{l:.2f}～{l+6:.2f}、Y{t:.2f}～{z:.2f} 验算天线区。')
        say(f'    天线投影与主板相交 {cutarea:.4f} mm²，距板边最窄 {antenna.distance(b):.3f}，U3.1、U3.18 焊盘到边最小 {padgap:.3f}。')
        if cutarea>.0001:say('    注意，当前板框尚未完全让开天线投影。')
        m=min((Point(x,y).distance(antenna)-1.9,i) for i,x,y in H[v])
        say(f'    投影距最近的 Ø3.8 螺丝头 H{m[1]} 为 {m[0]:.3f}。定位板和面壳选非金属，射频效果另测。')
    assert len(types)==1
    W,L=next(iter(types))
    nominal=chord(W,L,2.60)
    say(f'\n槽形核对   两耳槽孔均为 {W:.2f} × {L:.2f}，圆头，外跨 {11+W:.2f}。')
    say(f'    ALPS 推荐矩形孔 1.50(+0.10/0) × 2.60(+0.10/0)，外跨 12.50±0.05。五脚孔 Ø1.00(+0.10/0)。')
    say(f'    在实脚 2.50 高度两端，槽宽 {chord(W,L,2.50):.3f}。在建议矩形 2.60 两端，槽宽 {nominal:.3f}。')
    say('    圆端槽能覆盖 1.50 × 2.60 标称矩形。' if nominal>=1.5 else '    圆端槽不能完全覆盖厂家标称矩形，宜加长至 3.80。')
    say('    圆端有效宽按弦长算，成品孔值未含铣刀、板厂公差和电镀偏差。需要先取实件试插。')
    say('    防反装有两重依据。上排只有 D、E，A/C/B 中脚无对应上排孔。两排中心还错开 0.50，禁止强行压入。')
    (CHECK/'轴脚与模组开口.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8-sig')
    with (CHECK/'编码器逐脚.csv').open('w',encoding='utf-8-sig',newline='')as f:
        c=csv.writer(f);c.writerow(['版型','位号','引脚','网络','图纸 ΔX','图纸 ΔY','板 ΔX','板 ΔY','位置差','成品孔 mm','焊盘宽','焊盘长']);c.writerows(out)
    drawing(W,L)
def drawing(W,L):
    a=Sheet('A4','四枚编码器如何对正','ALPS EC11E15244G1   /   从键帽面看，进线 USB-C 在上沿。四颗方向相同，焊前先检全部七个孔。')
    a.title(42,'01    安装面   /   5 倍')
    a.text(106,42,'02    焊接面   /   左右镜像',3.8,PETROL,True)
    for i,center in enumerate((56,150)):
        sign=1 if not i else -1
        def axis(x,y):return center+sign*x*5,104+y*5
        a.r(center-42,48,84,117,'#f5f7f4',LINE,.18,4)
        a.text(center,56,'↑    J1    /    USB-C',2.8,MUTED,True,'middle')
        a.r(center-29.25,74,58.5,60,'#e2ece9',PETROL,.30,2.2)
        a.line(center,62,center,148,LINE,.22,'2 1')
        a.line(center-38,104,center+38,104,MUTED,.18,'2 1')
        if i==0:
            a.dot(center,104,17.5,'#f6fbf9',MUTED,.24)
            a.dot(center,104,15,'none',INK,.34)
            a.text(center,105,'Ø6',3.45,PETROL,True,'middle')
        else:
            a.text(center,102,'  座体在板背后',3.0,MUTED,False,'middle')
            a.text(center,110,'焊点朝向你',3.0,MUTED,False,'middle')
        for pin,u,v in ORDER:
            X,Y=axis(u,v)
            if pin.startswith('MP'):
                a.r(X-5.45,Y-(L+.63)*2.5,10.90,(L+.63)*5,GOLD,INK,.2,5.45)
                a.r(X-W*2.5,Y-L*2.5,W*5,L*5,'white',INK,.22,W*2.5)
                a.text(X,Y+17,pin,2.7,INK,True,'middle')
            else:
                if pin=='A':a.r(X-4.625,Y-4.625,9.25,9.25,'#f3b9a5',RUST,.33)
                else:a.dot(X,Y,4.625,GOLD,INK,.2)
                a.dot(X,Y,2.625,'white',INK,.2)
                a.text(X,Y+(11 if v>0 else 11),pin,3.58,RUST if pin=='A' else INK,True,'middle')
        a.text(center,160,'使用者方向   ↓',2.78,MUTED,False,'middle')
    a.title(177,'03    防呆线索与首件检查')
    for j,(s,d)in enumerate([
        ('两脚朝上','正视上排 D、E，中心距 5.00，离轴心 7.00。下排 A、C、B，间距 2.50，离轴心 7.50。'),
        ('方盘认 A','A 是安装面左下的方焊盘，翻到焊接面后位于右下。D/E 和 A/C/B 相差一脚，不能反装。'),
        ('两个侧耳',f'耳槽中心 X=±5.50，Y=0。圆端槽 {W:.2f} × {L:.2f}，外跨 {11+W:.2f}。五脚通孔 Ø1.05。'),
        ('先试插',f'原图耳片宽 2.50。圆端槽在两端的有效横宽 {chord(W,L,2.5):.3f}，电镀及卡脚回弹仍要试件核定。'),
        ('焊前检查','底座贴平 PCB，定位板能沿轴滑下，确认没有抬起或阻挡。先点焊一脚，确认垂直再焊其余。'),
        ('最后装钮','面壳落座后再按入旋钮。D 轴扁面方向随旋转而变，不要用它判断编码器安装方向。')]):
        y=188+j*12.2
        a.text(12,y,s,3.03,PETROL,True)
        a.text(35,y,d,2.93,INK)
        if j<5:a.line(12,y+4.2,198,y+4.2,LINE,.13)
    a.text(12,267,'放大图单位 mm。未给出公差的折弯和倒角为示意，孔位逐项比对见「核验 / 编码器逐脚.csv」。',2.88,MUTED)
    a.save('A4-编码器正反面','防反装图   /   E1、E2、E3、E4   /   请从上沿 USB-C 辨方向')
if __name__=='__main__':run()
