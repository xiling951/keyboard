"""Manual fiducial measurements from photos 03/04. No edits to photos.
Coordinate basis below is displayed 907 × 1209. Pixel marks in the tabulated order.
"""
from parts import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
SAMPLES={
'03':(
[(635.5,300.5),(635.3,411.5),(635.3,522.9),(635.7,633.9),
 (527.1,296.4),(527.0,409.8),(527.0,522.7),(527.6,634.5),
 (415.,290.6),(415.4,406.5),(416.,521.5),(416.6,634.6)],
[(698.8,795,97,102),(698.7,962.5,96,101),(510.,889,226,232),(199.0,915.0,254,251)],
(516.,820.,79.,81.)),
'04':(
[(713.5,327.1),(713.1,434.3),(712.3,542.2),(711.,650.3),
 (618.,313.6),(616.6,425.5),(614.8,537.5),(613.3,650.2),
 (514.3,299.7),(512.8,416.1),(511.0,533.0),(509.3,649.5)],
[(798.5,802.6,52.,64.),(802.5,961.0,51.,64.),(635.5,897.,197.,226.),(354.,952.,264.,267.)],
(652.5,830.,75.,83.))}
PITCH=np.array(KEYS)
AXES=np.array(KNOBS)[:,:2]
CENTRE=np.array([453.5,604.5])
RAYS=np.stack((np.cos(np.arange(360)*pi/180),np.sin(np.arange(360)*pi/180)),axis=1)
def projection(p,xyz):
    q=Rotation.from_rotvec(p[:3]).apply(xyz) + p[3:6]
    return q[:,:2]*p[6]/q[:,2:]+CENTRE
def fit(k,d,hole,guess=None):
    def xyz(p):
        planes=np.concatenate((np.zeros(12),[-p[7],-p[7],-p[8],-p[9]]))
        return np.column_stack([np.vstack((PITCH,AXES)),planes])
    obs=np.vstack((k,d[:,:2]))
    def residual(p):
        delta=projection(p,xyz(p))-obs
        return np.r_[delta[:12].flatten()/.8,delta[12:].flatten()/2.4,(p[7:]-[24.,26.,26.])/8.]
    if guess is None:guess=np.array([.10,.00,pi/2,40.,-66.,175.,1050.,24.,26.,26.])
    f=least_squares(residual,guess,bounds=([-2,-2,.5,-80,-195,50,450,13,13,13],[2,2,2.4,145,100,450,2700,43,43,43]))
    p=f.x
    out=[];scoop=[]
    for i,(x,y)in enumerate(AXES):
        z=xyz(p)[12+i,2]
        def extent(x,y,d):
            projected=projection(p,np.column_stack(((x,y)+RAYS*d*.5,np.full(len(RAYS),z))))
            return np.ptp(projected,axis=0)
        size=extent(x,y,20.)
        diameter=[20*d[i,2]/size[0],20*d[i,3]/size[1]]
        out.append(np.mean(diameter))
        if i==2:
            center=projection(p,np.array([[x,y,z],[x+1,y,z],[x,y+1,z]]))
            delta=np.linalg.solve((center[1:]-center[0]).T,hole[:2]-d[i,:2])
            scoop=[np.mean(hole[2:]*20/size),np.linalg.norm(delta)]
    err=projection(p,xyz(p))-obs
    return p,out+scoop,float(np.sqrt((err[:12]**2).sum()/12)),float(np.sqrt((err[12:]**2).sum()/4))
def run():
    outputs=[];summary=[];raw=[]
    for j,(photo,values)in enumerate(SAMPLES.items()):
        k,d,h=map(np.asarray,values)
        p,m,a,b=fit(k,d,h)
        print('Photo',photo,'P',np.round(p,2),'D',np.round(m,3),'Errors',a,b,flush=True)
        for i,u in enumerate(k):raw.append([photo,'K'+str(i+1),*u,'',''])
        for i,u in enumerate(d):raw.append([photo,'E'+str(i+1),*u])
        raw.append([photo,'指窝',*h])
        rng=np.random.default_rng(1359+j)
        perturb=[]
        for _ in range(90):
            fitout=fit(k+rng.normal(size=k.shape)*.8,d+rng.normal(size=d.shape)*[2.,2.,2.5,2.5],h+rng.normal(size=4)*[2.,2.,2.5,2.5],p)
            perturb.append(fitout[1])
        lo,hi=np.percentile(perturb,[5,95],axis=0)
        for i,n in enumerate(['E1顶面','E2顶面','E3顶面','E4顶面','偏心窝口','指窝偏心量']):
            outputs.append([photo,n,round(m[i],2),round(lo[i],2),round(hi[i],2)])
        summary.append(f'成品{photo}  12 处轴孔重投影均方根 {a:.2f} px，4 处钮顶心 {b:.2f} px，拟合焦距 {p[6]:.1f} px，拟合平面高度分别 {p[7]:.1f} / {p[8]:.1f} / {p[9]:.1f} mm。')
    for name,head,rows in [('照片人工标点',['成品图','部位','X px','Y px','投影宽 px','投影高 px'],raw),('照片钮径估计',['成品图','部位','等效 mm','扰动P05','扰动P95'],outputs)]:
        with (CHECK/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.writer(f);w.writerow(head);w.writerows(rows)
    (CHECK/'照片量测方法.txt').write_text('\n'.join(summary+[
        '标点以 907 × 1209 显示坐标为基准。原图 3024 × 4032，宽高分别等比换算，原文件不修改。',
        '已知 PCB 平面 12 孔与轴距，假定 4 钮中心在同名轴心正上方。用针孔模型解相机位姿、焦距和三组钮顶高度。主点固定图心，忽略镜头畸变。高度先验 24/26/26 mm，尺度 8 mm。',
        '用拟合相机投影 20 mm 圆，分别按两向投影包框与人工量取的可见顶面宽高换算后取均值。偏心量由指窝中心相对 E3 顶面中心的局部投影反解。',
        '扰动 90 次，轴孔中心 0.8 px，钮心与窝心 2 px，宽高 2.5 px，均为零均值高斯扰动的标准差。P05/P95 只说明对人工点位的敏感性，不能替代测量不确定度。',
        '估计只覆盖顶面可见边缘，不等于最大滚花外径或下环直径。压缩、透视、倒角、部分遮挡、焦距与原型轴高差都会带来系统误差。实际设计以加工尺寸及运动包络为准。'])+'\n',encoding='utf-8-sig')
if __name__=='__main__':run()
