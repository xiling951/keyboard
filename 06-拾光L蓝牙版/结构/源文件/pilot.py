"""One-key optional first article cut directly from the full left-column stack."""
from parts import *
from build import normalized, save3mf
from draw import Sheet,INK,LINE,PETROL,RUST,MUTED
import io
def run():
    ix,iy=KEYS[0];_,hx,hy=H['S'][0]
    zone=solid(box(-1.0,-.80,21.10,17.45),-15,7)
    # The jig is a literal section without extra support pillars or miniature labels.
    base0=base('S')^zone
    rack=wing()^zone
    top=plate('S')^zone
    ring=spacer(hx,hy)
    parts=[('1-base',base0,False,2,2),('2-carrier',rack,True,28,2),('3-plate',top,False,2,26),('4-spacer',ring,False,30,28)]
    assembly=[base0,rack,top,ring,socket_at(ix,iy),mx_base(ix,iy),slab(ix,iy-5.08,2.14,2.14,-.14,.81,.08)]
    screw=fastener(hx,hy,5.18)
    for a,b in itertools.combinations(assembly,2):
        assert (a^b).volume()<.0001
    for a in assembly[1:]:assert (a^screw).volume()<.0001
    tray=[]
    for n,g,flip,x,y in parts:
        a=normalized(g,flip)
        assert a.is_volume and a.body_count==1 and a.volume>0
        tray.append((n,a,x,y))
    path=HERE/'首件试装';path.mkdir(exist_ok=True)
    file=path/'K1-单键试装.3mf'
    save3mf(file,tray)
    group=tm.load_scene(file,process=True,validate=False)
    assert len(group.geometry)==len(tray)
    total=sum(a.volume for a in group.geometry.values())*.001
    original=sum(g.volume()for n,g,*_ in parts)*.001
    assert abs(total-original)<.00001
    info=[
        '拾光 SG12L   /   单键首件   /   一版 4 件',
        '直接截取 S 版左上角 K1 和 H1 的全尺寸实体。板窗、套筒和螺纹也适用于 C 版试配。',
        '包含 1 个底座切片、1 个载架切片、1 个定位板切片、1 个实际可用的 3.50 套筒。',
        '除套筒外，其余是用于试配的局部切片。请勿将它们拼回成品或用作手焊架替代件。',
        '组装时要用手托住另一端，单个螺钉无法限制平面旋转。试装件不带电，不含触点与铜箔。',
        '热点  H1 沉头、薄边、ST2×10 入柱、瀚源座朝向、灯桥及双窗、MX 卡合、背托柱间隙。',
        '3MF 回读  4 个闭合体，数字装配体无意外重叠。螺纹咬合除外。实际孔宽和强度须打印核验。',
        f'净体积  {total:.4f} cm³，按 1.27 g/cm³ 约 {1.27*total:.2f} g，未计支撑。',
        'SHA256  '+hashlib.sha256(file.read_bytes()).hexdigest()]
    (path/'试件说明.txt').write_text('\n'.join(info)+'\n',encoding='utf-8-sig')
    print('\n'.join(info[-3:]),flush=True)
    a=Sheet('A5','先打一个键，再决定是否打整套',f'单键试装   /   K1 + H1   /   3MF 内 4 件，实心约 {total*1.27:.2f} g。按 S 版左上角实尺截取，轴窗和螺钉也适用于 C 版。')
    def slice2(g,z):
        loops=g.slice(z).to_polygons()
        return list(loops)
    a.title(42,'01   底座   /   从上看')
    a.text(111,42,'02   载架   /   灯桥朝上',3.7,PETROL,True)
    a.title(121,'03   定位板   /   沉头朝上')
    a.text(111,121,'04   套筒   /   侧视叠放',3.7,PETROL,True)
    for j,(m,x,y,h) in enumerate([(base0,20,49,-11.8),(rack,112,49,-.35),(top,20,128,4.0)]):
        a.begin(x,y,3.4)
        a.contour(slice2(m,h),'#e5f2ee',INK,.065)
        if j==0:
            a.contour(slice2(m,-5.0),'#c7e1da',PETROL,.085)
        if j==1:
            a.r(ix-1.07,iy-5.08-1.07,2.14,2.14,'none',RUST,.09,.15)
            a.contour(slice2(socket_at(ix,iy),-2.60),'none',PETROL,.075)
        if j==2:a.dot(hx,hy,1.72,'none',RUST,.09)
        a.line(ix-1,iy,ix+1,iy,MUTED,.055)
        a.line(ix,iy-1,ix,iy+1,MUTED,.055)
        a.text(hx,hy-2.6,'H1',.77,RUST,True,'middle')
        a.end()
    a.begin(117,144,3.4)
    for g,col in [(base0,'#dde9de'),(rack,'#c2e4db'),(top,'#ecf0ef'),(ring,'#f4d8b3'),(screw,'#bd856a')]:
        a.contour(slice2(g.rotate((90,0,0)),hy),col,INK,.055)
    a.end()
    for j,(text,co) in enumerate([('1.50',PETROL),('3.50',RUST),('1.60',PETROL)]):a.text(190.7,131+j*8.5,text,3.0,co,True)
    a.text(111,193,'通过 H1 的剖面，数字为各层厚度。',2.8,MUTED)
    a.title(205,'试装检查')
    for j,t in enumerate([
        '取一枚热插拔座、三脚轴、2020 灯和 ST2×10 沉头螺钉。先断电干装，不需要焊接。',
        '检查轴座凸台能否从背面穿进孔，灯在轴心上方，落在宽 0.72 的窄桥，线尾从双窗穿过。',
        '将套筒放在 H1，叠上定位板。用手托住轴座，校正插针后垂直装轴。检查轴座有无翘起。',
        '载架落在底柱上，单螺钉只轻锁，手扶另一端。头径 3.8，H1 头高出约 0.18，检查薄边有无裂纹。',
        '试插一颗键帽。按到底应能自己回弹。若孔或窗偏紧，优先改局部补偿，勿缩放整机。',
        '除套筒可回用外，其余三件仅用于验证。3MF 内载架已翻面便于打印，装配时要把灯桥翻到上方。']):
        y=215+j*10.1
        a.text(12,y,str(j+1).zfill(2),3.05,PETROL,True)
        a.text(20,y,t,2.91)
    a.save('A5-单键首件试装','全尺寸试件的局部示意图   /   放大 3.4 倍   /   尺寸 mm')
if __name__=='__main__':run()
