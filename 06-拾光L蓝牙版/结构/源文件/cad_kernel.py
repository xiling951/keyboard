"""Small OCCT boundary representation backend. Everything in mm, single-threaded."""
from pathlib import Path
import sys,os,math,itertools,hashlib,json,csv,time,zipfile
HERE=Path(__file__).resolve().parent.parent
from importlib.util import find_spec
# A scoped project cache may be included on the original workstation. Prefer an
# existing virtualenv installation, then the isolated build cache when available.
if find_spec('OCP') is None:
    tmp=HERE.parent.parent/'_work'/'sgl'/'mech'/'step-run-R5'/'ocp'
    if (tmp/'OCP').is_dir():sys.path.insert(0,str(tmp))
from OCP.gp import gp_Pnt,gp_Vec,gp_Dir,gp_Ax1,gp_Ax2,gp_Trsf,gp_Pln
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakePolygon,BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeWire,BRepBuilderAPI_MakeFace,BRepBuilderAPI_Transform)
from OCP.BRepPrimAPI import (BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeCone,BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakePrism,BRepPrimAPI_MakeRevol,BRepPrimAPI_MakeSphere)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse,BRepAlgoAPI_Cut,BRepAlgoAPI_Common
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepGProp import BRepGProp
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GProp import GProp_GProps
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopoDS import TopoDS_Compound,TopoDS
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopTools import TopTools_ListOfShape
from OCP.BRep import BRep_Builder
from OCP.GC import GC_MakeArcOfCircle
from OCP.TopLoc import TopLoc_Location
from OCP.TCollection import TCollection_ExtendedString as Ext
from OCP.TDataStd import TDataStd_Name
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool,XCAFDoc_ColorGen
from OCP.TDocStd import TDocStd_Document
from OCP.Quantity import Quantity_Color,Quantity_TOC_sRGB
from OCP.Interface import Interface_Static
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs
from OCP.Message import Message,Message_Fail
import parts as P
import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

def pnt(p):return gp_Pnt(*[float(i)for i in p])
def solids(s):
    exp=TopExp_Explorer(s,TopAbs_SOLID);ls=[]
    while exp.More():ls.append(exp.Current());exp.Next()
    return ls
def bounds(s):
    b=Bnd_Box();BRepBndLib.AddOptimal_s(s,b,False,False)
    return np.asarray(b.Get())
def volume(s):
    g=GProp_GProps();BRepGProp.VolumeProperties_s(s,g);return g.Mass()
def count(s):return len(solids(s))
class Part:
    def __init__(self,obj):self.obj=obj
    def __add__(self,b):return op(BRepAlgoAPI_Fuse,self,[b])
    def __sub__(self,b):return op(BRepAlgoAPI_Cut,self,[b])
    def __xor__(self,b):return op(BRepAlgoAPI_Common,self,[b])
    def move(self,t):return Part(BRepBuilderAPI_Transform(self.obj,t,True).Shape())
    def rotate(self,ang):
        a=self
        for k,d in enumerate(ang):
            if not d:continue
            t=gp_Trsf();t.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(*[int(i==k)for i in range(3)])),math.radians(d))
            a=a.move(t)
        return a
    def translate(self,p):
        if p==(0,0,0):return self
        t=gp_Trsf();t.SetTranslation(gp_Vec(*map(float,p)));return self.move(t)
    def right_handed(self):
        t=gp_Trsf();t.SetMirror(gp_Ax2(gp_Pnt(),gp_Dir(0,1,0)));return self.move(t)
    def volume(self):return volume(self.obj)
    def check(self):
        if self.obj.IsNull() or not BRepCheck_Analyzer(self.obj).IsValid() or volume(self.obj)<=1e-7:
            raise ValueError(('invalid boundary',bounds(self.obj),volume(self.obj)))
        return self
def compound(parts):
    c=TopoDS_Compound();builder=BRep_Builder();builder.MakeCompound(c)
    for s in parts:builder.Add(c,s.obj)
    return Part(c)
def op(factory,part,tools):
    if not tools:return part
    a=TopTools_ListOfShape();b=TopTools_ListOfShape()
    a.Append(part.obj)
    for t in tools:b.Append(t.obj)
    algo=factory();algo.SetArguments(a);algo.SetTools(b)
    algo.SetNonDestructive(True);algo.SetRunParallel(False);algo.SetFuzzyValue(1.e-7);algo.Build()
    if not algo.IsDone():raise ValueError('boolean operation failed')
    return Part(algo.Shape())
def cut(obj,tools):return op(BRepAlgoAPI_Cut,obj,list(tools))
def add(objs):return op(BRepAlgoAPI_Fuse,objs[0],list(objs[1:]))
def rod(x,y,d,a,b,n=None,end=None):
    ax=gp_Ax2(gp_Pnt(x,y,a),gp_Dir(0,0,1))
    return Part((BRepPrimAPI_MakeCylinder(ax,d/2,b-a)if not end or abs(end-d)<1e-8 else BRepPrimAPI_MakeCone(ax,d/2,end/2,b-a)).Shape())
def sphere(x,y,z,r):return Part(BRepPrimAPI_MakeSphere(gp_Pnt(x,y,z),r).Shape())
def segment(p,q,r):
    a=pnt(p);b=pnt(q);return Part(BRepPrimAPI_MakeCylinder(gp_Ax2(a,gp_Dir(gp_Vec(a,b))),r,a.Distance(b)).Shape())
def ring(points):
    m=BRepBuilderAPI_MakePolygon()
    for pt in points:m.Add(pnt(pt))
    m.Close();return m.Wire()
def curved(paths):
    # Alternating sequences of tangent points. Reduce exact circles to analytic arcs.
    m=BRepBuilderAPI_MakeWire()
    for i,curve in enumerate(paths):
        u=pnt(curve[0]);v=pnt(curve[-1])
        if len(curve)>1 and u.Distance(v)>1e-6:
            m.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(u,pnt(curve[len(curve)//2]),v).Value()).Edge())
        nxt=pnt(paths[(i+1)%len(paths)][0])
        if v.Distance(nxt)>1e-6:m.Add(BRepBuilderAPI_MakeEdge(v,nxt).Edge())
    return m.Wire()
def block_wire(p,r,z,inset):
    samples=P.rounded(p,r,z,inset)
    return curved([samples[i:i+13]for i in range(0,len(samples),13)])
def rect_wire(x,y,w,h,r,z):
    if r<=0:return ring([(x+k*w/2,y+j*h/2,z) for k,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    if abs(min(w,h)/2-r)<1e-7:
        a=(w-2*r)/2;b=(h-2*r)/2
        if a>b:return curved([[(x+a,y-r,z),(x+a+r,y,z),(x+a,y+r,z)],[(x-a,y+r,z),(x-a-r,y,z),(x-a,y-r,z)]])
        return curved([[(x-r,y-b,z),(x,y-b-r,z),(x+r,y-b,z)],[(x+r,y+b,z),(x,y+b+r,z),(x-r,y+b,z)]])
    return block_wire([(x+k*w/2,y+j*h/2)for k,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],[r]*4,z,0)
def loft(ws):
    gen=BRepOffsetAPI_ThruSections(True,True,1e-6)
    gen.CheckCompatibility(False)
    for w in ws:gen.AddWire(w)
    gen.Build()
    if not gen.IsDone():raise ValueError('loft failed')
    return Part(gen.Shape())
def rrloft(x,y,sections):return loft([rect_wire(x,y,w,h,r,z)for z,w,h,r in sections])
def rounded_block(p,r,profiles):return loft([block_wire(p,r,z,i)for z,i in profiles])
def prism(face,height):return Part(BRepPrimAPI_MakePrism(face,gp_Vec(0,0,height)).Shape())
def slab(x,y,w,h,a,b,r=0):
    if r and abs(w-h)<1e-8 and abs(2*r-w)<1e-8:return rod(x,y,w,a,b)
    if r:return prism(BRepBuilderAPI_MakeFace(rect_wire(x,y,w,h,r,a)).Face(),b-a)
    return Part(BRepPrimAPI_MakeBox(gp_Pnt(x-w/2,y-h/2,a),w,h,b-a).Shape())
def punch(x,y,w,h,a=-2.,b=1.):return slab(x,y,w,h,a,b,min(w,h)/2)
def solid(g,a,b):
    items=[]
    for poly in P.pieces(g):
        p=orient(poly.simplify(.00001),sign=1)
        make=lambda seq:ring([(x,y,a)for x,y in list(seq.coords)[:-1]])
        f=BRepBuilderAPI_MakeFace(make(p.exterior))
        for hole in p.interiors:f.Add(make(hole))
        items.append(prism(f.Face(),b-a))
    return items[0]if len(items)==1 else compound(items)
def turned(points,n=0):
    f=BRepBuilderAPI_MakeFace(ring([(x,0,z)for x,z in points])).Face()
    return Part(BRepPrimAPI_MakeRevol(f,gp_Ax1(gp_Pnt(),gp_Dir(0,0,1))).Shape())
def loc(x,y,z):
    t=gp_Trsf();t.SetTranslation(gp_Vec(x,-y,z));return TopLoc_Location(t)
class Product:
    def __init__(self,title,palette):
        self.title=title;self.palette=palette
        self.app=XCAFApp_Application.GetApplication_s()
        self.doc=TDocStd_Document(Ext('MDTV-XCAF'));self.app.NewDocument(Ext('MDTV-XCAF'),self.doc)
        self.st=XCAFDoc_DocumentTool.ShapeTool_s(self.doc.Main());self.ct=XCAFDoc_DocumentTool.ColorTool_s(self.doc.Main())
        self.root=self.st.NewShape()
        TDataStd_Name.Set_s(self.root,Ext(title));self.groups={};self.refs={};self.register=[]
    def put(self,grp,name,color,part,off=(0,0,0),master=None):
        if grp not in self.groups:
            node=self.st.NewShape();TDataStd_Name.Set_s(node,Ext(grp))
            self.groups[grp]=node
            TDataStd_Name.Set_s(self.st.AddComponent(self.root,node,TopLoc_Location()),Ext(grp))
        k=master or name
        if k not in self.refs:
            actual=part.right_handed().check().obj
            label=self.st.NewShape();self.st.SetShape(label,actual);TDataStd_Name.Set_s(label,Ext(k))
            rgb=bytes.fromhex(self.palette.get(color,color))
            self.ct.SetColor(label,Quantity_Color(*[n/255 for n in rgb],Quantity_TOC_sRGB),XCAFDoc_ColorGen)
            self.refs[k]=(label,count(actual),volume(actual),bounds(actual))
        label,n,vol,bb=self.refs[k];x,y,z=off
        TDataStd_Name.Set_s(self.st.AddComponent(self.groups[grp],label,loc(x,y,z)),Ext(name))
        self.register.append([grp,name,k,n,round(vol,7),*[round(i,6)for i in bb+np.array([x,-y,z]*2)]])
    def save(self,target):
        self.st.UpdateAssemblies()
        writer=STEPCAFControl_Writer()
        Interface_Static.SetCVal_s('write.step.schema','AP214IS')
        Interface_Static.SetCVal_s('write.step.unit','MM')
        Interface_Static.SetIVal_s('write.surfacecurve.mode',0)
        writer.SetColorMode(True);writer.SetNameMode(True)
        assert writer.Transfer(self.doc,STEPControl_AsIs)
        assert writer.Write(str(target))==IFSelect_RetDone
        with target.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='')as f:
            out=csv.writer(f);out.writerow(['分组','实例','零件','实体数','体积 mm³','Xmin','Ymin','Zmin','Xmax','Ymax','Zmax']);out.writerows(self.register)
        print('Saved',target.name,len(self.register),sum(r[3]for r in self.register),target.stat().st_size,flush=True)

