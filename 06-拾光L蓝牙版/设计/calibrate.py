"""Recover reference datums from two orthographic images. No resizing, tracing by eye or retouching."""
from pathlib import Path
from PIL import Image
from scipy import ndimage
import numpy as np, json, csv,hashlib,math
ROOT=Path(__file__).resolve().parents[1]; REF=ROOT.parent/'01-原作资料';OUT=ROOT/'核验'
cfg=json.loads((ROOT/'设计/requirements.json').read_text(encoding='utf8'))
def load(name):
    p=REF/(name+'.png')
    return np.asarray(Image.open(p).convert('RGB'),dtype='int32').transpose(2,0,1),hashlib.sha256(p.read_bytes()).hexdigest()
def objects(mask):
    a,n=ndimage.label(mask,np.ones((3,3),dtype=bool))
    for i,(y,x) in enumerate(ndimage.find_objects(a),1):
        yield ((x.start+x.stop-1)/2,(y.start+y.stop-1)/2,x.stop-x.start,y.stop-y.start,int((a[y,x]==i).sum()))
(r,g,b),p_hash=load('12键4旋钮定位板')
squares=sorted([i for i in objects((r==g)&(r==b)&(r>=50)) if 49<=i[2]<=53 and 49<=i[3]<=53 and i[4]>2390],key=lambda q:(round(q[1]/10),q[0]))
assert len(squares)==12,squares
pitch=cfg['center_pitch'];px=np.median(np.diff(np.array([i[0] for i in squares]).reshape(3,4),axis=1))/pitch
plate_origin=np.array([9.25,9.25])
edges=list(objects((r>116)&(b>115)&(g<125)))
outline=max(edges,key=lambda p:p[-1])
width,height=(np.array(outline[2:4])-1)/px
# Rotary apertures include a 2 px key at the lower edge, not part of the shaft centre.
encoder_cuts=sorted([i for i in objects((r==g)&(r==b)&(r>=50)) if 41<=i[2]<=46 and 43<=i[3]<=48 and i[4]>1600],key=lambda q:(round(q[1]/10),q[0]))
assert len(encoder_cuts)==4,encoder_cuts
(r,g,b),b_hash=load('12键4旋钮键盘PCB新')
dark=[v for v in objects((r==g)&(g==b)&(r>20)) if 13<=v[2]<=16 and 13<=v[3]<=16 and v[0]>280 and v[0]<536]
holes=sorted([v for v in dark if v[4]>125],key=lambda q:(round(q[1]/10),q[0]))
assert len(holes)==12,holes
# Centre of the two rectangular plated tabs, not the electrical pins.
tabs=[p for p in objects((r==g)&(r>20)) if 5<=p[2]<=8 and 11<=p[3]<=15 and p[0]>575 and p[4]>49]
pairs=sorted([((u[0]+v[0])/2,(u[1]+v[1])/2) for u in tabs for v in tabs if 34<=v[0]-u[0]<=39 and abs(u[1]-v[1])<1.2],key=lambda q:(round(q[1]/10),q[0]))
assert len(pairs)==4,pairs
pcb_origin=np.array([261.9,17.6])
def xy(p,origin):return (np.array(p[:2])-origin)/px
target=[np.array(cfg['key_origin'])+pitch*np.array([i%4,i//4]) for i in range(12)]+[np.array(q[:2])for q in cfg['knobs']]
out=[]
for i,(a,b,t) in enumerate(zip(squares+encoder_cuts,holes+pairs,target)):
    p,q=xy(a,plate_origin),xy(b,pcb_origin)
    if i>=12:p[1]-=1/px
    out.append([f'K{i+1}' if i<12 else f'E{i-11}',*p,*q,*t,np.linalg.norm(t-p),np.linalg.norm(t-q)])
file=OUT/'轴心基准.csv'
with file.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['位号','原定位板 X','原定位板 Y','原 PCB X','原 PCB Y','设计 X','设计 Y','距定位板中心','距 PCB 中心'])
    for tag,*q in out:w.writerow([tag]+[round(float(s),3) for s in q])
err=max(max(i[-2:])for i in out)
diff=max(abs(width-cfg['outline'][0]),abs(height-cfg['outline'][1]))
report=f"""SG12L　原作机械标定
原定位板 PNG　SHA256 {p_hash}
原 PCB 预览 PNG　SHA256 {b_hash}
以正面左上为原点，X 向右，Y 向下。单位 mm。以标准 1U 间距 {pitch} mm 对应 {px*pitch:.2f} 像素标定，每像素约 {1/px:.3f} mm。
提取 12 个矩形轴孔、12 个轴心孔、4 个编码器开口和 4 对固定脚，按行排序。定位板像素原点取 (9.25,9.25)，PCB 图取 (261.9,17.6)。
定位板轮廓中心线估计 {width:.3f} × {height:.3f}，设计目标 {cfg['outline'][0]} × {cfg['outline'][1]}。
16 个轴心相对两张图的最大欧氏距离为 {err:.3f}。像素筛查容限 0.45 mm，板框筛查容限 0.35 mm。
这是基于公开预览图的几何估计，不能反推出原始 CAD 公差。轴体、旋钮帽、开槽和外壳以本次配套图为准，不承诺与原作外壳互换。
"""
(OUT/'轴心基准.txt').write_text(report,encoding='utf-8-sig')
print(report)
assert err<.45 and diff<.35,(err,diff)

