"""Deterministic SG12L EasyEDA Pro V3 folder sources. Validate before use. No SQLite or cloud edits."""
from footprints import *
import stackup
import base64,hashlib,time,datetime,subprocess,sys,collections,os
from copy import deepcopy
from functools import lru_cache
SRC=Path(__file__).resolve().parent
REPO=ROOT.parent
WRK=REPO/'_work/sgl'
SKILL=Path(os.environ.get('EASYEDA_FORMAT_SKILL',str(WRK/'docs/easyeda-format-skill/skill_zh-cn')))
AGENT=REPO/'07-嘉立创Agent'
DEFAULTS=json.loads((SRC/'pro_defaults.json').read_text(encoding='utf8'))
def enc(s):return json.dumps(s,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def uid(*key):return hashlib.sha256(enc([NAME,*key]).encode()).hexdigest()[:16]
def u(x):return round(x/.0254,5)
def path(points):
    P=[(u(p[0]),u(-p[1]))for p in points]
    if P[0]!=P[-1]:P.append(P[0])
    return [*P[0],'L',*(v for p in P[1:]for v in p)]
class Doc:
    def __init__(self,t,id,meta,canvas=None):
        self.t=t;self.id=id;self.items=[];self.seen=set()
        self.put('DOCHEAD',dict(docType=t,client=uid('client'),uuid=id,updateTime=stamp,version=str(stamp),editVersion='3.0.0',user=dict(uuid='',username='',nickname='')))
        if canvas is not None:self.put('CANVAS',canvas,'CANVAS')
        self.put('META',meta,'META')
    def put(self,t,d,id=None):
        idx=len(self.items)
        g=dict(type=t,ticket=idx)
        if t!='DOCHEAD':
            if not id:id=uid(self.id,t,idx)
            if id in self.seen:raise ValueError((self.t,id))
            self.seen.add(id);g['id']=id
        self.items.append(enc(g)+'||'+enc(d)+'|\n')
        return id
    def putgeom(self,t,attrs,id=None):
        return self.put(t,dict(partitionId='',groupId='',locked=False,zIndex=-1,**attrs),id)
    def txt(self):return ''.join(self.items)
    def pcbattr(self,parent,key,val,id='',z=0,x=None,y=None,vis=False,rot=0,sz=30):
        data=dict(partitionId='',groupId='',parentId=parent,layerId=3+z,x=x,y=y,key=key,value=val,keyVisible=False,valueVisible=vis,fontFamily='default',fontSize=sz,strokeWidth=5.2,bold=False,italic=False,origin='CENTER_MIDDLE',angle=rot,reverse=False,expansion=0,mirror=bool(z),locked=False,zIndex=-1,specialColor=None)
        self.put('ATTR',data,id or parent+uid(self.id,parent,key))
def canvas():
    return dict(originX=0,originY=0,unit='mm',gridXSize=10,gridYSize=10,snapXSize=1,snapYSize=1,altSnapXSize=.5,altSnapYSize=.5,gridType='NONE',multiGridType='NONE',multiGridRatio=5,highlightValue=.5,layerBrightness='NORMAL')
def defaults(doc):
    for t,i,d in deepcopy(DEFAULTS[doc.t]):
        if stackup.apply(doc,t,i,d,enc):continue
        if t in ['PREFERENCE','SILK_OPTS','D3_ATTRIBUTE','PANELIZE']:continue
        if t=='RULE'and 'COPPER' in i:
            # Direct connections, in particular for exposed thermal pads.
            for k in ('sglPad','mulPad'):d['ruleContext'][k]['content'][0]['connType']='DIRECT'
        if t=='RULE'and '"SAFE"' in i:
            # Increase pour clearance at board cutouts and non-plated holes from 10 to 14 mil.
            for layer in d['ruleContext']['safeSpacing']:
                rows=layer['content']
                for row in rows[8:12]:row[7]=max(row[7],14)
        if t=='RULE'and '"SOLDER"' in i:
            # JLC 2025 LDI recommendation for new two-sided orders, 1:1 pads.
            d['ruleContext'].update(padTopExpan=0,padBotExpan=0)
        if t=='LAYER':
            d['layerId']=json.loads(i)[1]
            if d.get('inactiveColor')=='#a.492f':d['inactiveColor']='#0a492f'
        if t=='PRIMITIVE':
            if len(json.loads(i))>2:continue
            d.update(display=True,pick=True)
        doc.put(t,d,i)
def local(item,x,y,w=0,h=0):
    x-=item['x'];y-=item['y']
    for _ in range(item['rot']//90):x,y,w,h=y,-x,h,w
    if item['side']==1:x=-x
    return round(x,5),round(y,5),w,h
def packages(s):
    pads_by=collections.defaultdict(list)
    for p in s['pads']:pads_by[p['ref']].append(p)
    groups={}; ids={}
    for ref,it in s['parts'].items():
        data=[]
        for p in pads_by[ref]:
            x,y,w,h=local(it,p['x'],p['y'],p['w'],p['h'])
            drill=p['drill']
            if isinstance(drill,list)and it['rot']%180:drill=drill[::-1]
            data.append(dict(x=x,y=y,w=w,h=h,d=drill,plated=p['plated'],form=p['form'],pin=p['pin']))
        pkg=uid('land',it['pkg'],data)
        role=ref.rstrip('0123456789')
        family=(it['value']if role in ['U','TP','J']else role)
        sym=uid('symbol',pkg,family)
        dev=uid('device',sym,it['value'])
        ids[ref]=(pkg,sym,dev)
        if pkg not in groups:groups[pkg]=(ref,data)
    return ids,groups,pads_by
def pid(pkg,j):return uid(pkg,'pad',j)
def fill(d,layer,pts,net='',id=None):
    return d.putgeom('FILL',dict(netName=net,layerId=layer,width=0,fillStyle='SOLID',path=[pts]),id)
def land(pkg,r,pads,it):
    d=Doc('FOOTPRINT',pkg,dict(title=it['pkg'],description='SG12L '+it['pkg'],tags=['SG12L'],source=''),canvas())
    defaults(d)
    for j,p in enumerate(pads):
        x,y,w,h,hole=[p[k]for k in ['x','y','w','h','d']]
        if not p['plated']:
            fill(d,12,['CIRCLE',u(x),u(-y),u(hole/2)],id=pid(pkg,j));continue
        form={'padType':('RECT'if p['form']=='rect'else 'ELLIPSE'if w==h else 'OVAL'),'width':u(w),'height':u(h)}
        if p['form']=='rect':form['radius']=0
        drill=None;ra=0
        if isinstance(hole,list):
            drill=dict(holeType='SLOT',width=u(max(hole)),height=u(min(hole)),cornerRadius=0)
            ra=90 if hole[1]>hole[0]else 0
        elif hole:drill=dict(holeType='ROUND',width=u(hole),height=u(hole),cornerRadius=0)
        # Reduced EP paste area on the WSON makes hand reflow less prone to floating.
        paste=u(-.12)if r=='U6'and p['pin']=='13'else None
        d.putgeom('PAD',dict(netName='',layerId=12 if drill else 1,num=p['pin'],centerX=u(x),centerY=u(-y),padAngle=0,hole=drill,defaultPad=form,specialPad=[],padOffsetX=0,padOffsetY=0,relativeAngle=ra,plated=True,padType='NORMAL',topSolderExpansion=None,bottomSolderExpansion=None,topPasteExpansion=paste,bottomPasteExpansion=paste,connectMode=None,spokeSpace=None,spokeWidth=None,spokeAngle=None,unusedInnerLayers=[],padLen=0,propagationDelay=0,attrsMap={}),pid(pkg,j))
    d.pcbattr('','Footprint',it['pkg'],uid(pkg,'fpattr'))
    d.pcbattr('','Designator',r.rstrip('0123456789')+'?',uid(pkg,'refattr'))
    return d
def device(ref,it,pkg,sym,dev):
    props={'Add into BOM':'no' if ref.startswith(('TP','H'))or it['pkg'].startswith('LAND-') else 'yes','Convert to PCB':'yes','Symbol':sym,'Footprint':pkg,'Designator':ref.rstrip('0123456789')+'?','Name':it['value'],'Value':it['value'],'Manufacturer Part':it['value'],'Supplier Footprint':it['pkg']}
    return Doc('DEVICE',dev,dict(title=it['value'],tags=['SG12L'],source='',images=[],attributes=props))
def libraries(s,ids,groups,schematic=False):
    docs={}
    for pkg,(ref,plist)in groups.items():
        it=s['parts'][ref]
        docs[pkg]=land(pkg,ref,plist,it)
    for ref,it in s['parts'].items():
        pkg,sym,dev=ids[ref]
        if schematic and sym not in docs:
            import schematic as sch
            docs[sym]=sch.symbol(ref,it,sym,groups[pkg][1],Doc,{p['pin']for p in s['pads']if p['ref']==ref and p['plated'] and not p['net']})
        if dev not in docs:docs[dev]=device(ref,it,pkg,sym,dev)
    return docs
def textitem(d,lay,x,y,txt,sz=1.35,ang=0):
    d.putgeom('STRING',dict(layerId=lay,x=u(x),y=u(-y),text=txt,fontFamily='default',fontSize=u(sz),strokeWidth=u(.16),bold=False,italic=False,origin='CENTER_MIDDLE',angle=ang,reverse=False,expansion=0,mirror=lay==4))
MCP_NETS={'C3_DM','C3_DP'}|{'HU'+s for s in 'MP'}|{f'H{i}{j}' for i in 'CAKD'for j in 'MP'}|{'XO','XI'}
def pcb(s,ids,bypart,board,title,routed):
    d=Doc('PCB',uid(title,'pcb'),dict(title=title,parent='',source='',board=board,zIndex=1),canvas())
    defaults(d)
    for n in sorted({p['net']for p in s['pads']} - {''}):
        d.put('NET',dict(netType=None,specialColor=None,retLine=True,differentialName=None,isPositiveNet=False,equalLengthGroupName=None),enc(['NET',n]))
    d.putgeom('POLY',dict(netName='',layerId=11,width=u(.15),path=path(s['edge']),polyType='BOARD_OUTLINE'))
    for a,b,c,e,w in s['slots']:
        fill(d,12,['R',u(a-w/2),u(-b+w/2),u(c-a+w),u(w),0,u(w/2)])
    for ref,it in s['parts'].items():
        pkg,sym,dev=ids[ref];z=it['side'];angle=(180*z-it['rot'])%360 # JLCEDA flips Y on back, CAD source reflects X
        cid=uid('pcbcomp',ref)
        dd=enc(dict(name=it['value'],source='',uuid=dev))
        attrs={'Reuse Block':'','Group ID':'','Channel ID':'$1I1','Unique ID':uid('uid',ref),'DeviceName':dd}
        d.putgeom('COMPONENT',dict(layerId=1+z,x=u(it['x']),y=u(-it['y']),angle=angle,attrs=attrs,pinSwap=False,pinSwapInfo={},footprintPrimitives=True),cid)
        d.pcbattr(cid,'Footprint',pkg,cid+uid(pkg,'fpattr'),z=z,rot=angle)
        d.pcbattr(cid,'Designator',ref,cid+uid(pkg,'refattr'),z=z,x=u(it['x']),y=u(-it['y']))
        d.pcbattr(cid,'Device',dev,cid+'e0',z=z)
        for j,p in enumerate(bypart[ref]):
            if not p['plated']:continue
            d.put('PAD_NET',dict(partitionId='',padNet=p['net'],padLen=None,propagationDelay=None,attrsMap={}),enc(['PAD_NET',cid,p['pin'],pid(pkg,j)]))
    for n,z,w,x,y,a,b in s['tracks']:
        if routed:continue
        d.putgeom('LINE',dict(netName=n,layerId=z+1,startX=u(x),startY=u(-y),endX=u(a),endY=u(-b),width=u(w)))
    for n,x,y,o,h in s['vias']:
        if routed:continue
        d.putgeom('VIA',dict(netName=n,ruleName='',centerX=u(x),centerY=u(-y),holeDiameter=u(h),viaDiameter=u(o),viaType='NORMAL',topSolderExpansion=None,bottomSolderExpansion=None,unusedInnerLayers=[],propagationDelay=0))
    for ref,z,x,y,a,b,w in s['silk']:
        d.putgeom('LINE',dict(netName='',layerId=3+z,startX=u(x),startY=u(-y),endX=u(a),endY=u(-b),width=u(w)))
    for item in s.get('text',[]):textitem(d,*item)
    if routed:
        pp=s.get('pours',[])
        for idx,layer in enumerate(([1,2,15,16] if stackup.FOUR else [1,2]) if pp else []):
            pts=pp[idx%2]
            d.putgeom('POUR',dict(netName='GND',layerId=layer,width=.2,name='GND_'+str(layer),order=idx,path=[path(pts)],pourType=dict(pourType='SOLID',fineness=8),keepIsland=False))
    return d
def validate(paths,folder):
    reports=folder;reports.mkdir(exist_ok=True,parents=True)
    passed=True
    def run(out,args):
        with (reports/(out+'.json')).open('wb')as f:
            rc=subprocess.run(['node',*args],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=360)
        if rc.returncode:print('Check',out,'failed',flush=True)
        return rc.returncode==0
    passed=run('atoms',[AGENT/'validate_atoms.cjs',SKILL,*paths])
    for p in paths:passed=run(p.name,[SKILL/'validate-source.js',p,'--json'])and passed
    if not passed:raise ValueError('Native format validation failed, see '+str(reports))
def write(p,s):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('w',encoding='utf-8',newline='\n')as f:f.write(s)
def create(stage='placed',tag=''):
    global stamp
    stamp=int(time.time()*1000)
    layout=OUT/('placement.json' if stage=='placed' else 'layout.json')
    s=json.loads(layout.read_text(encoding='utf8'))
    with_sch=stage=='project'
    name=NAME+'-'+stage+tag
    work=WRK/'native'/name
    file=work/(name+'.eprj3')
    if file.exists():raise FileExistsError('Use a fresh working revision for an existing project '+name)
    pcbname=NAME+'-'+('G4' if stackup.FOUR else CFG['revision'])
    board=uid('logical board')
    ids,groups,by=packages(s)
    lib=libraries(s,ids,groups,with_sch)
    pd=pcb(s,ids,by,board,pcbname,stage!='placed')
    pack=''.join(item.txt()for item in lib.values())
    pp=work/'pcb'/(pcbname+'.epcb2')
    write(pp,pack+pd.txt())
    paths=[pp]
    profile=dict(boards={board:dict(uuid=board,title=NAME,zIndex=1)},schematics={},sheets={},pcbs={pd.id:dict(uuid=pd.id,title=pcbname,board=board,parent_uuid='',source='',version=str(stamp),updateTime=stamp)},panels={},blockSymbols={},owner='',simSchematics={},simulations={})
    if with_sch:
        import schematic as sch
        paths.extend(sch.build(work,s,ids,lib,profile,board,Doc,stamp))
    validate(paths,QA/'native'/name)
    now=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    header=dict(name=name,owner_uuid='',creator_uuid='',created_at=now,updated_at=now,modifier_uuid='',content='SG12L | LOCAL ENGINEERING REVIEW | NO ORDER',archive=False,cbb_project=0,thumb='',ticket=1,g_ticket=1,boards=[],block_symbol_attrs_groups={},default_sheet='',branch_uuid='',pcb_count=1,format='folder',profile=profile)
    write(file,json.dumps(header,ensure_ascii=False,indent=2))
    manifest=dict(name=name,**stackup.stack_info(),pcb_title=pcbname,draw_all=stage!='placed',mcp_nets=sorted({t[0]for t in s['tracks']}) if stage!='placed' else [],pcbId=pd.id,stage=stage,design_sha256=hashlib.sha256(layout.read_bytes()).hexdigest(),files={str(p.relative_to(work)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [file,*paths]})
    write(QA/'native'/name/'manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    print(name,stage,len(groups),'footprints,',len(s['parts']),'instances,',len(s['tracks']),'tracks,',file,flush=True)
if __name__=='__main__':create(*(sys.argv[1:] or ['placed']))

