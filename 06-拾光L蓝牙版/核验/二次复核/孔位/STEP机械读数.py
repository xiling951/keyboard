"""针对 LCK 产品页下载的那一份 STEP 提取顶点。仅量名义位置，不能用作公差核准。"""
import pathlib,re,hashlib
P=pathlib.Path
F=P(__file__).resolve().parent
if hashlib.sha256((F/'LCK815.step').read_bytes()).hexdigest()!='e8fdd6e266a11c96a48d7039c9ab26bafe638690ac5fab5b546719408ff844b2':raise ValueError('Public reference model changed')
records={};verts=[]
for line in (F/'LCK815.step').open(encoding='gbk',errors='replace'):
 if a:=re.match(r"#(\d+) = CARTESIAN_POINT \( 'NONE',\s+\( ([^()]*) \)",line):
  t=[float(x)for x in a[2].split(',')]
  if len(t)==3:records[int(a[1])]=t
 if a:=re.match(r"#(\d+) = VERTEX_POINT \( 'NONE', #(\d+)",line):verts.append(int(a[2]))
points=[records[k]for k in verts if k in records]
print(len(records),len(verts),len(points))
lo=[min(p[i]for p in points)for i in range(3)]
hi=[max(p[i]for p in points)for i in range(3)]
print(lo,hi,[round(b-a,4)for a,b in zip(lo,hi)])
points=[[round(x-a,4)for x,a in zip(p,lo)]for p in points]
assert len(verts)==len(points)==3478
# 模型 XYZ 依次为高、宽、纵向深度。取中心顶点和脚尖直段附近顶点，不执行装配推理。
def interval(v):
    a,b=min(v),max(v)
    return round(a,4),round(b,4),round((a+b)/2,4)
print('壳脚坐标区间及中点，宽向及纵深向')
for left in (True,False):
    for front in (True,False):
        pts=[(x,y,z) for x,y,z in points if x<.9 and (y<4.47)==left and (z<4.7)==front]
        print(*(interval(v)for v in list(zip(*pts))[1:]))
edges=sorted(set(y for x,y,z in points if z>7.69))
assert len(edges)==32
c=[(a+b)/2-4.47 for a,b in zip(edges[::2],edges[1::2])]
pairs=[[0,1],[2,3]]+[[j] for j in range(4,12)]+[[12,13],[14,15]]
hro=[-3.2,-2.4,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.4,3.2]
print('第几脚(横向从零起)、组中线、HRO盘中线、横向偏差、裸铜横向最小包边')
for pair,ref in zip(pairs,hro):
    a,b=edges[2*pair[0]]-4.47,edges[2*pair[-1]+1]-4.47
    mid=(a+b)/2
    half_width=.30 if len(pair)==2 else .15
    print(pair,*[round(v,4) for v in (mid,ref,mid-ref,min(a-(ref-half_width),ref+half_width-b))])
print('焊尾底到壳脚下端约',min(x for x,y,z in points if z>7.69))
