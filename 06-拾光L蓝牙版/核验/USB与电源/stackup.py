"""Compare hypothetical outer-layer cross sections against two adjacent-ground-plane stack examples.
All units in mm. Inputs, assumptions and interpretation are explained in 四层对比.md.
"""
from pathlib import Path
import csv,math
import numpy as np
from field_example import odd,mesh,solve,C
def sample(w,s,h,er,g,dx,coat):
    # Split the finite-volume cells exactly at every dielectric/copper boundary.
    t=.035
    top=.0127;film=.02032;side=.0127
    left=s/2;right=left+w;ext=15.
    extra=[left-side,right+side]+([right+g-side] if g else [])
    x=mesh(sorted([0.,left,right,ext]+([right+g]if g else [])+(extra if coat else [])),dx)
    y=mesh(sorted([-h,0.,t,ext]+([film,t+top] if coat else [])),dx)
    X,Y=np.meshgrid(x,y)
    pos=(X>=left)&(X<=right)&(Y>=0)&(Y<=t)
    fixed=pos|(X==0)|(Y==-h)
    if g:fixed|=(X>=right+g)&(Y>=0)&(Y<=t)
    u,r=np.meshgrid((x[:-1]+x[1:])/2,(y[:-1]+y[1:])/2)
    relative=np.where(r<0,er,1.)
    if coat:
        over=(u>=left-side)&(u<=right+side)
        if g:over|=u>=right+g-side
        relative[(r>0)&((r<film)|(over&(r<t+top)))]=3.8
    ca=solve(x,y,1,fixed,pos)
    ce=solve(x,y,relative,fixed,pos)
    return 2/(C*math.sqrt(ca*ce)),ce/ca
def main():
    base=sample(.25,.22,1.5,4.3,.25654,.003,False)[0]
    assert abs(base-odd(.25,.22,1.5,.035,4.3,.25654,.003,15.)[0])<1e-7
    print("PASS - 2D mixed-cell dielectric operator matches the uncoated layered case")
    cases=[("J3平行",.25,.22),("U3直线",.19,.23),("U1斜段",.205,.685/math.sqrt(2)-.205),
           ("J1和J2保护器下",.25,1.65),("J3绕行示意",.25,2.85)]
    rows=[["截面示例","线宽/mm","边间距/mm","同层地隙/mm","覆阻焊","叠层示例","介质厚度/mm","相对介电常数",
           "粗网格差分/Ω","细网格差分/Ω","步长变化差值/Ω","有效介电常数"]]
    for name,w,s in cases:
        for g in (None,.25654):
            for mask in (False,True):
                values=[]
                for lab,h,er in [('2L示例',1.5,4.3),('4L名义示例',.2104,4.4),('4L外层等效示例',.18034,4.6)]:
                    rough,_=sample(w,s,h,er,g,.007,mask)
                    fine,eff=sample(w,s,h,er,g,.003,mask)
                    assert abs(rough-fine)<1.5,(name,lab,rough,fine)
                    rows.append([name,w,round(s,6),g or "无","是"if mask else "否",lab,h,er,
                                 round(rough,5),round(fine,5),round(fine-rough,5),round(eff,6)])
                    values.append(round(fine,2))
                assert values[0]>values[1]>values[2]
                print(name,g,"mask" if mask else "bare",*values,flush=True)
    with Path(__file__).with_name("同走线四层对比.csv").open("w",newline="",encoding="utf-8-sig") as f:
        csv.writer(f).writerows(rows)
    assert len(rows)==61
    print("PASS - 60 layer comparisons, each checked twice, no change in outer trace geometry")
if __name__=="__main__":main()
