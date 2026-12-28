"""Geometric (not RF simulation) clearances from the 6 × 18 mm C3 antenna reservation."""
from parts import *
from fit import assembly,bbox_gap
from wiring import LINES,path_parts
def calc():
    rows=[];notes=[]
    def note(s):print(s,flush=True);notes.append(s)
    note('拾光 12L   /   天线端面和整段的几何距离   /   单位 mm')
    note('采用已给出的整段 RF 预留框，Z 用一整块模组的保守高度。真实辐射导体形状、场强和方向性不在此模型内。')
    note('“端面”只取朝左的 18 mm 长边。整段还包括离馈电点较近的部分。紧邻的自有地、信号和器件分开列。')
    note('板上导体为 layout.json 给出的焊盘、过孔和线段。不含实铺铜、内层平面、过孔环附加铜、电镀外延、焊锡或模组自身金属。')
    for v,q in P.items():
        raw=PROJECT/'电路'/v/'layout.json'
        layout=read('电路/'+v+'/layout.json')
        assert layout['pads']==q['pads'] and layout['edge']==q['edge']
        l,t,r,b=q['rf'][0]
        elem=next(z for z in q['bodies']if z[0]=='U3')
        low=-1.6-elem[-1];hi=-1.60
        note(f'\n{v}   X{l:.2f}～{r:.2f}，Y{t:.2f}～{b:.2f}，Z{low:.2f}～{hi:.2f}')
        note('    layout SHA256 '+hashlib.sha256(raw.read_bytes()).hexdigest())
        note('    左起为类别、最近端面物体和距离、最近整段物体和距离。')
        targets=[solid(box(l,t,l+.00001,b),low,hi),solid(box(l,t,r,b),low,hi)]
        xy=[LineString([(l,t),(l,b)]),box(l,t,r,b)]
        g=assembly(v)
        def row(k,near):
            record=(v,k,near[0][1],round(near[0][0],3),near[1][1],round(near[1][0],3))
            rows.append(record)
            note(f'    {k}    {record[2]} {record[3]:.3f}    /    {record[4]} {record[5]:.3f}')
        def metric(k,items):
            if isinstance(items,list):items={n:g[n]for n in items}
            val=[]
            for target in targets:
                result=(200,'无')
                for n,u in sorted(items.items(),key=lambda item:bbox_gap(target.bounding_box(),item[1].bounding_box())):
                    d=bbox_gap(target.bounding_box(),u.bounding_box())
                    if d>=result[0]:break
                    # Short-circuit with current best upper bound, avoiding distance truncation.
                    result=min(result,(target.min_gap(u,result[0]+.001),n))
                val.append(result)
            row(k,val)
        metric('塑料面壳',['壳']);metric('塑料底盒',['底']);metric('非金属定位板',['定位板'])
        metric('装饰铭牌',['名牌'])
        metric('板栓实体',[n for n in g if n.startswith('栓')])
        metric('底壳栓实体',[n for n in g if n.startswith('壳栓')])
        metric('EC11 座与脚',[f'E{i}' for i in range(1,5)])
        metric('旋钮扫掠压到底',{f'E{i}':rod(x,y,d if i<4 else 37.4,g[f'钮{i}'].bounding_box()[2]-.8,29)for i,(x,y,d)in enumerate(KNOBS,1)})
        metric('键帽松开',[f'帽{i}' for i in range(1,13)])
        metric('键帽全按',{f'K{i}':g['帽'+str(i)].translate((0,0,-4))for i in range(1,13)})
        metric('轴座外包络',[f'座{i}'for i in range(1,13)])
        metric('外接 USB 座',[f'J{i}'for i in (1,2,3)])
        metric('假设 USB 线头',[f'线插{i}'for i in (1,2,3)])
        metric('灯带线平出至壳外',{a['net']:slab(a['x'],a['y']+4.05,.90,8.40,.12,1.02,.18)for a in q['pads'] if a['ref']=='J4'})
        metric('其余元件包络',[p[0]for p in q['bodies']if p[0][0]not in 'KEJ' and p[0]!='U3'])
        if v=='S':
            metric('S 手焊线',{f'{net}_{a}_{j}':c for net,a,b,path in LINES for j,c in enumerate(path_parts(path))})
        for kind in ['模组焊盘','其他金属焊盘','过孔','明线']:
            items=[]
            if kind=='过孔':
                for n,x,y,d,h in layout['vias']:items.append((n,disc(x,y,d),0))
            elif kind=='明线':
                for n,z,w,x,y,u,h in layout['tracks']:
                    if z not in (0,1):continue
                    items.append((n+('·正面' if not z else '·背面'),slot(x,y,u,h,w),0 if z else 1.6))
            else:
                for a in q['pads']:
                    if not a['plated'] or ((a['ref']=='U3')!=(kind=='模组焊盘')):continue
                    fun=rect if a['form']=='rect'else oblong
                    items.append((a['ref']+'.'+a['pin'],fun(a['x'],a['y'],a['w'],a['h']),0 if a['z'] else 1.6))
            if items:row(kind,[min((hypot(plane.distance(p),z),n)for n,p,z in items)for plane in xy])
        note('    H4 螺丝头外圆平面投影净距 3.10，螺杆径 2。表内的螺钉距离使用头和螺杆的三维组合。')
    note('\n注意  本表仅作机械和相对位置评估，不是射频仿真或合格结论。模组之外未建模的线材需在装配时复查。')
    note('乐鑫参考  https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html')
    note('开口避开天线下方，但机内未达到各向 15 mm 的推荐间隔。保留非金属定位板、面壳及铭牌，避免金属漆和屏蔽膜。建议实测前后方向与装壳前后的距离、丢包及断连。')
    with (CHECK/'天线距离.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['板型','类别','近端面物件','距端面 mm','近整个保留区物件','距保留区 mm']);w.writerows(rows)
    (CHECK/'天线距离.txt').write_text('\n'.join(notes)+'\n',encoding='utf-8-sig')
if __name__=='__main__':calc()
