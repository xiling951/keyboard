"""Read back the manufactured tray and shell for straight insertion and vertical fit."""
from parts import *
def read_body(v,top=False):
    f=OUT/v/('01-top-shell.stl' if top else '02-tray.stl')
    model=tm.load(f,process=True,validate=False)
    if top:
        model.apply_scale([1,1,-1]);model.apply_translation([-4.30,-4.30,TOP])
    else:
        model.apply_scale([1,-1,1]);model.apply_translation([-4.30,98.10,TRAY])
    m=M(mf.Mesh64(np.array(model.vertices),np.array(model.faces,dtype=np.uint64)))
    assert m.status()==mf.Error.NoError and m.volume()>0
    assert np.max(np.abs(np.asarray(m.bounding_box())[0:2]+4.30))<.0001
    return m,hashlib.sha256(f.read_bytes()).hexdigest()
def main():
    out=[];log=[]
    def line(t):log.append(t);print(t,flush=True)
    def test(note,g,h,bound=.0001):
        d=g.min_gap(h,100)
        assert d>bound-.00005,(v,note,d)
        out.append([v,note,round(d,4)]);return d
    line('拾光 12L   /   接口与进出路径   /   mm')
    line('直接回读已摆正的底盒和面壳 STL，按打印方向逆变换。Z0 为 PCB 正面。')
    line('轴线正直、插头居中。拔出路径沿轴向再延伸 40。插头前缘紧挨插座壳口，不留额外金属颈。')
    line('J1/J2 按 HRO TYPE-C-31-M-12，后脚、前脚、定位柱三组独立尺寸推出前伸 0.48 / 0.49 / 0.49，取 0.48，口心 Z−3.23。')
    line('J3 按首韩 AF 90° ZJWG ZB 第 1 页。口心 −1.60−6.90+5.70/2 = −5.65。外伸随定位和外壳冲压变化，插头按保守前伸 2.0，插座另测 3.5。')
    for v,q in P.items():
        top,st=read_body(v,True)
        base,sb=read_body(v)
        board=solid(BOARDS[v],-1.6,0)
        line('\n'+v+' 版')
        line('  面壳 SHA256 '+st)
        line('  底盒 SHA256 '+sb)
        # Test the actual horizontal recess plane. A 17.5 x 4.0 patch must be fully supported.
        patch=slab(124.82,48.65,4.,17.5,TRAY+.001,UA_RECESS_Z-.001)
        assert (patch-base).volume()<.0001
        assert (patch.translate((0,0,1.20))^base).volume()<.0001
        line('  已从底盒回读 17.5 × 4.0 矩形区域，1.20 厚度实体完整，向上无残料。')
        j=q['parts']
        assert all(j[f'J{i}']['side']==1 for i in [1,2,3])
        assert [j[f'J{i}']['rot']for i in [1,2,3]]==[180,270,270]
        # Match the datasheet component-view pin direction after mounting on back.
        by={p['ref']+'.'+p['pin']:p for p in q['pads'] if p['ref']in ('J1','J2','J3') and p['pin']}
        for ref,axis in [('J1','x'),('J2','y')]:
            ids='A1B12 A4B9 B8 A5 B7 A6 A7 B6 A8 B5 A9B4 A12B1'.split()
            poses=[by[ref+'.'+k][axis] for k in ids]
            assert sorted(poses)==poses
        assert [by['J3.'+k]['net']for k in '1234']==['PORT5','HAM','HAP','GND']
        assert [round(by['J3.'+k]['y'],2)for k in '1234']==[45.15,47.65,49.65,52.15]
        x=j['J2']['x']
        for i,(l,t,r,b,h) in enumerate([(98.76,-.49,107.74,6.87,3.40),
             (x-6.87,24.66,x+.49,33.64,3.40),(x-11.70,41.98,x+3.50,55.32,7.10)]):
            rect=box(l,t,r,b)
            # Housing lowered over seated sockets, populated board onto tray.
            cs=test(f'J{i+1} 合上面壳',solid(rect,-34,-1.6),top)
            cb=test(f'J{i+1} 主板垂直入盒',solid(rect,-1.6-h,20),base)
            line(f'  J{i+1} 焊好插座后垂直入盒 / 盖上壳的扫掠净距  {cb:.3f} / {cs:.3f}')
        for mode,w in [('常用窄头',12.),('宽头对照',13.6)]:
            plugs=[plug(v,i,w,more=40)for i in range(3)]
            for i,g in enumerate(plugs):
                name=f'{mode} J{i+1} '
                a=test(name+'至面壳',g,top)
                b=test(name+'至底盒',g,base)
                c=test(name+'至板边',g,board)
                f=g.bounding_box()[2]-(TRAY-1.50)
                line(f'  {name}进出扫掠，至面壳 / 底盒 / PCB / 桌面  {a:.3f} / {b:.3f} / {c:.3f} / {f:.3f}')
            gaps=[test(mode+' J%d/J%d 互距'%(i+1,k+1),plugs[i],plugs[k])for i,k in [(0,1),(0,2),(1,2)]]
            line('  '+mode+' 三口齐插互距  J1/J2 %.3f，J1/J3 %.3f，J2/J3 %.3f'%tuple(gaps))
        ca=test('J3 低偏 0.225 后下缘至底盒',plug(v,2,more=40,az=UA_Z-.225),base,.524)
        line(f'  J3 插口中心再降 0.225，17.5 × 10 直头至底盒仍有 {ca:.3f}。')
        # Trial scenario: cable casing shifted toward the shoulder and nose reduced.
        for wd in [12.,13.60]:
            p=plug(v,1,wd,reach=.28,more=40).translate((0,-.20,0))
            d=p.min_gap(board,2)
            if wd==12:assert d>.25
            line(f'  假设 J2 前伸降至 0.28，包胶朝上沿偏 0.20，宽 {wd:.1f} 至板边 {d:.3f}，'+('可能接触。'if d<.001 else'尚有名义余量。'))
        # Encoders remain bare during closure. Sweep their widest section.
        shafts=add([rod(x,y,7.05,-13,25) for x,y,_ in KNOBS])
        ds=test('合盖时编码器裸柄',shafts,top)
        # Rectangular prism is a conservative model of each tongue sliding towards -Y.
        tongues=add([slab(x,74,3.42,30.94,-10.35,-7.96)for x in BADGETABS])
        a=test('铭牌插舌平推至面壳',tongues,top);b=test('铭牌插舌平推至底盒',tongues,base)
        line(f'  合盖裸柄至壳 {ds:.3f}。铭牌双舌平推至壳 / 底盒 {a:.3f} / {b:.3f}。')
    line('\n底盒局部减薄 0.80，槽底 Z−11.40。满厚区至桌面 2.70，保留底厚 1.20 和脚垫 1.50。最外缘 0.25 倒角处，侧面竖直段最短约 0.95。')
    line('0.40 喷嘴，0.20 或 0.15 层，实心通底连续 6 或 8 层。槽口朝上，无悬空顶。建议槽底区域实心，外圈至少三道，首层同厚。')
    line('按矩形悬臂的简化弯曲估算，忽略两侧连板，含过渡取跨度 5.35、厚 1.20，弹性模量假设 1100 N/mm²。')
    for width in [17.50,5.]:
        stress=6*5*5.35/(width*1.20**2);dy=4*5*5.35**3/(1100*width*1.20**3)
        line(f'假设施加 5 N 向下端载、受力宽 {width:.1f}，根部弯曲应力 {stress:.2f} MPa，端挠度 {dy:.3f} mm。')
    line('以上只比较分布和集中载荷，不是材料强度试验。正常直插时外皮与槽底无接触，此唇不承担插拔载荷，不应用它撬拔设备。')
    line('插头尺寸指紧靠金属头的外皮。未检验弯头、偏置大外壳、实际锁止深度、焊接和打印误差叠加、导通、负载或耐久。')
    with (CHECK/'接口路径.csv').open('w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f);wr.writerow(['板型','测量对象','名义间隔 mm']);wr.writerows(out)
    (CHECK/'接口路径.txt').write_text('\n'.join(log)+'\n',encoding='utf-8-sig')
if __name__=='__main__':main()
