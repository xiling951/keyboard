"""Create a relative, offline side-by-side photo index. Does not copy or edit reference photos."""
from pathlib import Path
from html import escape as E
import csv,json
here=Path(__file__).resolve().parent.parent
def csvdata(path):
    with path.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def output():
    photos=[
        ('青粉数字版','00 的前景左机','对照00','红环 E3 和两枚直纹银钮。0 帽下部有 Ins，8、4、6、2 带方向符号。用无字牌保留折角与两道短槽。','照片选件/00-红环无窝/E3-red-ring.stl','红环钮 STL'),
        ('粉色功能键版','01 的前景右机','01-','F9～F12 在上、F1～F4 在下。E3 采用偏心指窝，E4 为菱纹和外扩下环。铭牌文字、装饰符号与颜色分界由本项目绘制。','加工/樱花粉F区/12颗键帽.3mf','F 区 3MF'),
        ('图案数字帽','02 左侧浅色机','对照02','冰淇淋、叶片和 0 三个位置分别对应数字层的删除、退格和数字 0。图案为重绘的通用轮廓。灯色、光泽和键帽顶面曲率会随材料而变。','照片选件/02-图案数字区/12颗图案件帽.3mf','图案件帽 3MF'),
        ('指窝与花牌','03 安装轴体前','对照03','按照片拟合相机。两枚小钮可见顶面约 14.4 mm，选 Ø15 直纹款。窝口约 11.0 mm，窝心偏移约 9.4 mm。可切到叠看，核对轴心和机身轮廓。','加工/樱花粉F区/badge-pink.stl','花牌 STL'),
        ('蓝绿细钮版','04 安装轴体前','对照04','另一台小钮的可见顶面只有约 9.4 mm，换用 Ø10 细钮。中间和下方的大钮仍用标准件。照片里的商业字样换为自绘铭牌。','照片选件/04-小旋钮/两枚细钮.3mf','细钮 3MF'),
        ('定位板','05 右侧定位板','13-','对照十二个方窗、两道长槽、九道短槽和四颗编码器的让位。两大钮各有两处灯孔，固定点和局部槽口按本工程 PCB 更新。','预览/A1-两版定位板实尺.svg','1:1 孔位图'),
        ('热插拔座与板背','06 原作背面','10-','整板 C 版沿用十二只座的排布。增加 ESP32-C3 与配套电路，内角留出天线悬空开口。左右翻转可从 USB 口辨认。','装配透视.html','查看可拆模型'),
        ('编码器方向','07 直立编码器','12-','原图为可见花轴，本项目按已选 ALPS Ø6 扁位轴做孔。机械中心和旋钮位置保留，花轴与 D 轴不能混插。','预览/A4-编码器正反面.svg','引脚方向图'),
        ('PCB 正面','08 未装轴','11-','正面以机械轴心和灯位置为基准，元件型号、布局、丝印及部分过孔另行设计。右侧画面省略插座与编码器，便于看清孔位。','核验/固定点.csv','固定点 CSV'),
        ('板上集线器','09 板背接口侧','03-','一个上行 USB-C 和两个下行口。主控及集线器均在内部，侧面留插头包胶空间。右图为成品机身从接口一侧观察。','预览/A2-装配剖面与接口.svg','接口剖面图'),
        ('整板背面','10 正看板背','10-','成品板已旋转到进线口朝上。右侧模型保留十二个座和三处外部 USB 口。非原作电路复印件，背面可见的模组与天线开口属于本项目。','预览/C-樱花粉-装配.glb','C 装配 GLB')]
    data=[]
    for i,p in enumerate(photos):
        title,where,mask,caption,target,label=p
        dest='预览/'+next((here/'预览').glob(mask+'*.png')).name
        source=f'../../01-原作资料/成品{i:02}.jpeg'
        assert (here/source).is_file() and (here/target).exists()
        data.append(dict(title=title,where=where,source=source,dest=dest,caption=caption,link=target,label=label))
    r=csvdata(here/'核验/照片钮径估计.csv')
    metrics=[]
    marks=['标准顶 13.94，倒角外缘 14.72，直纹最大 15','细钮顶 9.40，直身 10，底环 11.8','平面 30.46，倒角外缘 31.72，直纹最大 32','平面 32.58，菱纹最大 34，下环 37.4','球面开口 11.48，深 2.01','指窝中心偏离轴心 9.32']
    for j in range(6):
        cells=[r[j]['部位']]
        for a in (r[j],r[j+6]):cells.append(a['等效 mm']+'<small> '+a['扰动P05']+'～'+a['扰动P95']+'</small>')
        cells.append(marks[j]);metrics.append('<tr>'+''.join('<td>'+x+'</td>'for x in cells)+'</tr>')
    keys=csvdata(here.parent/'固件/VIA/四层键位.csv')
    layers=[]
    for i in range(4):
        rows=[z for z in keys if z['层']=='L'+str(i)]
        assert len(rows)==24
        groups={}
        for h in rows:groups[(h['实体位置'],h['动作'])]=h['说明']
        body=''
        for j in range(12):
            k='K'+str(j+1)
            body+='<div class="key"><small>'+k+'</small><b>'+E(groups[k,'按下'])+'</b></div>'
        dials=''
        for j in range(4):
            k='E'+str(j+1)
            dials+='<tr><td>'+k+'</td>'+''.join('<td>'+E(groups[k,a])+'</td>'for a in ['逆时针','按下','顺时针'])+'</tr>'
        layers.append([body,dials])
    raw=(here/'源文件/compare.html.in').read_text(encoding='utf-8-sig')
    html=raw.replace('PHOTO_DATA',json.dumps(data,ensure_ascii=False)).replace('DIAL_DATA',json.dumps(layers,ensure_ascii=False)).replace('SIZE_TABLE',''.join(metrics))
    (here/'原图对照.html').write_text(html,encoding='utf-8')
    print(len(data),'photo pairs',len(keys),'actions')
if __name__=='__main__':output()
