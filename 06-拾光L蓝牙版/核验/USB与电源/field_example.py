"""Two-dimensional odd-mode sensitivity examples. NOT a PCB impedance certificate.
Lengths in mm. The conductance network is per unit propagation length, in F/m.
Run python -B -X utf8 field_example.py. Requires numpy and scipy only.
"""
from pathlib import Path
import csv,math
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

EPS=8.8541878128e-12
C=299792458.
def mesh(breaks,d,ratio=1.17):
    # Symmetric geometric grading places fine cells on both sides of each corner.
    a=[breaks[0]]
    for left,right in zip(breaks,breaks[1:]):
        width=right-left
        n=max(1,math.ceil(math.log1p(width*(ratio-1)/(2*d))/math.log(ratio)))
        h=ratio**np.arange(n)
        delta=np.concatenate([h,h[::-1]])
        nodes=left+width*np.cumsum(delta)/np.sum(delta)
        a.extend(nodes[:-1].tolist()+[right])
    return np.array(a)

def solve(x,y,er,mask,volts):
    # Finite volume. Each dual face receives the parallel sum of its half cells.
    nodes=np.arange(len(x)*len(y)).reshape((len(y),len(x)))
    hy=np.diff(y);hx=np.diff(x)
    if np.ndim(er)==0:
        sheet=EPS*np.where(y[1:]<=0,er,1.)
        gx=.5*(np.r_[0.,hy*sheet]+np.r_[hy*sheet,0.])[:,None]/hx[None,:]
        gy=.5*(np.r_[0.,hx]+np.r_[hx,0.])[None,:]*sheet[:,None]/hy[:,None]
    else:
        assert er.shape==(len(hy),len(hx))
        sheet=EPS*er
        ax=sheet*hy[:,None];ay=sheet*hx[None,:]
        gx=.5*(np.pad(ax,((0,1),(0,0)))+np.pad(ax,((1,0),(0,0))))/hx[None,:]
        gy=.5*(np.pad(ay,((0,0),(0,1)))+np.pad(ay,((0,0),(1,0))))/hy[:,None]
    a=np.r_[nodes[:,:-1].ravel(),nodes[:-1,:].ravel()]
    b=np.r_[nodes[:,1:].ravel(),nodes[1:,:].ravel()]
    g=np.r_[gx.ravel(),gy.ravel()]
    matrix=sp.coo_matrix((np.r_[g,g,-g,-g],(np.r_[a,b,a,b],np.r_[a,b,b,a])),
                          shape=(nodes.size,nodes.size)).tocsc()
    v=volts.astype(float).ravel()
    free=np.flatnonzero(~mask.ravel())
    v[free]=spsolve(matrix[free,:][:,free],-(matrix@v)[free])
    assert -1e-9<=v.min()<=v.max()<=1+1e-9
    charge=matrix@v
    energy2=float(np.sum(g*(v[a]-v[b])**2))
    assert abs(np.sum(charge[volts.ravel()==1])-energy2)<1e-7*energy2
    return energy2

def odd(w,s,h,t,er,ground,dx,outer):
    left=s/2;right=left+w
    outer=max(outer,4*max(h,right))
    x=mesh([0.,left,right]+([right+ground] if ground else [])+[outer],dx)
    y=mesh([-h,0.,t,outer],dx)
    X,Y=np.meshgrid(x,y)
    metal=(X>=left)&(X<=right)&(Y>=0)&(Y<=t)
    fixed=metal|(X==0)|(Y==(-h))
    if ground:fixed |= (X>=right+ground)&(Y>=0)&(Y<=t)
    ca=solve(x,y,1,fixed,metal)
    ce=solve(x,y,er,fixed,metal)
    return 2/(C*math.sqrt(ca*ce)),ca*1e12,ce*1e12,ce/ca

def tests():
    # Exact benchmark: unit-depth, dielectric-filled parallel plates, insulated sides.
    x=mesh([0.,.31,1.87],.005)
    y=mesh([-1.52,-.1,0.],.005)
    X,Y=np.meshgrid(x,y);a=Y==0
    parallel=solve(x,y,4.2,a|(Y==-1.52),a)
    nominal=EPS*4.2*1.87/1.52
    assert abs(parallel/nominal-1)<1e-9
    print(f"PASS parallel plates C = {parallel*1e12:.8f} pF/m, relative error {abs(parallel/nominal-1):.3g}")

def main():
    tests()
    rows=[["截面示例","线宽/mm","线边间距/mm","对面地距/mm","铜厚/mm","介电常数","外侧同面地间距/mm",
           "角部目标步长/μm","外边界/mm","空气电容/pF每米","介质电容/pF每米","有效介电常数","奇模阻抗/Ω","差分阻抗/Ω"]]
    for label,w,s in [("J3直线",.250,.220),("U3直线",.190,.230),("U1斜段",.205,.685/math.sqrt(2)-.205)]:
        for coplanar in [None,.25654]:
            for h,er in [(1.5,4.3),(1.5,3.9),(1.5,4.6),(1.4,4.3)]:
                values=[]
                for d,limit in [(.006,15.),(.002,15.),(.002,30.)]:
                    Z,ca,ce,eff=odd(w,s,h,.035,er,coplanar,d,limit)
                    values.append(Z)
                    rows.append([label,w,round(s,6),h,.035,er,coplanar or "无",d*1e3,limit,
                                 round(ca,6),round(ce,6),round(eff,6),round(Z/2,4),round(Z,4)])
                assert max(values)-min(values)<1.5
                if er==4.3 and h==1.5:print(label,coplanar,[round(z,3)for z in values])
    with Path(__file__).with_name("截面算例.csv").open("w",newline="",encoding="utf-8-sig") as f:
        csv.writer(f).writerows(rows)
    print("PASS - 72 hypothetical cross-sections, mesh and outer boundary sensitivity < 1.5 ohm for each case")
if __name__=="__main__":main()
