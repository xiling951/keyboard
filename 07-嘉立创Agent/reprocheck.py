"""Physically compare published SG12L Gerbers with fresh native exports.
Run: python reprocheck.py TAG... after build.py rebuild. Read-only for both designs.
"""
from build import HOME,A,C,STAGES,workspace,revision,slug,tagcheck,need,data,sha,dump,pinned
import argparse,sys,os,re,json,subprocess,zipfile,hashlib,datetime
from pathlib import Path
def require_equal(x,y,k):
    need(x==y,k+' changed')
def compare(project,qpath,receipt):
    doc=data(qpath/'publication.json')
    need(doc.get('ok')and doc['project']==receipt and doc['can_order']is False,'Unsafe publication')
    for base,keys in ((project,'files'),(qpath,'evidence')):
        for n,key in doc[keys].items():
            p=base/n
            need(p.resolve().is_relative_to(base.resolve()) and sha(p)==key,'Unexpected change to '+n)
    cam=data(qpath/'CAM.json')
    assert cam['ok']and not cam['opens']and not cam['shorts']and not cam['floating']
    control=data(qpath/'replay.json');drc=data(qpath/'drc.json')
    need(control['ok']and control['cam']and control['networks']==cam['real_nets'],'Unreviewed design')
    need(drc['detail']['state']=='passed' and not drc['detail']['totalCount']and drc['rats']['total']==0 and not drc['rats']['hasMore'],'DRC')
    dest=project/doc['gerber']
    require_equal(cam['gerber_sha256'],sha(dest),'Gerber')
    return dest.parent,control
def stripped(file):
    if file.name=='IPC-D-356A.ipc':
        return [s for s in file.read_bytes().splitlines()if not s.startswith((b'C  Project Name:',b'C  Date:',b'C  Time:'))]
    if file.name=='PcbInfo.txt':
        return [s for s in file.read_text(encoding='utf-8-sig').splitlines() if not s.startswith(('工程标题:', '时间:'))]
    if file.name=='Netlist.net':
        b=data(file);del b['projectId'];return b
    return file.read_bytes()
def inspect(label):
    stage=workspace(label)
    j=data(stage/'job.json')
    need(not j['can_order'] and j['tag']==label and j['completed']==list(STAGES),'Incomplete rebuild')
    need(j['baseline']==pinned(),'Delivery changed')
    var,stack=j['variant'],j['stack']
    need(var in ['full','compact'] and stack in ['two','7628'],'Stack or variant')
    v=slug(var)
    official=revision(var,'R5' if stack=='two' else 'G4')
    fresh=revision(var,label)
    require_equal(fresh,j['revision'],'Rebuild identity')
    points={k:sha(stage/C/'电路'/k)for k in j['baseline']if k.startswith(v+'/')}
    need(points==j['layout'] and all(u==j['baseline'][k]for k,u in points.items()),'Placement/route/io')
    os.environ['SG12L_VARIANT']=var
    sys.path.insert(0,str(HOME/C/'设计'))
    import camcheck
    objs=[];controls=[];folders=[]
    for root,rev in [(HOME/C,official),(stage/C,fresh)]:
        qa=root/'核验'/v
        q=qa/'native'/rev/'reopen'
        dst,summary=compare(root,q,rev)
        folders.append(dst);controls.append(summary)
        camcheck.QA=qa
        camcheck.OUT=root/'电路'/v
        ob=camcheck.CAM(rev,True)
        ob.layers()
        need(not ob.errors,'CAM layer reconstruction failed')
        objs.append(ob)
    for key in ['eda','readback','components','schematic_pins','networks','layout_sha256','stackup','enIG_estimated_pct','enIG_with_walls_pct']:
        require_equal(controls[0][key],controls[1][key],key)
    L,R=objs
    need(L.board.equals(R.board),'Outline changed')
    require_equal(L.layer.keys(),R.layer.keys(),'Layer set')
    require_equal(sorted(L.z.namelist()),sorted(R.z.namelist()),'Gerber file list')
    checks={}
    for layer in sorted(L.layer):
        a,b=L.layer[layer],R.layer[layer]
        gap=a.symmetric_difference(b)
        exact=a.equals(b)
        need(exact or (a.buffer(.006).covers(b) and b.buffer(.006).covers(a)),layer+' exceeds tolerance')
        checks[layer]=dict(exact_surface=exact,area_xor_mm2=round(gap.area,9),within_6um=True)
    for drill in ['Drill_PTH_Through.DRL','Drill_PTH_Through_Via.DRL','Drill_NPTH_Through.DRL']:
        def commands(z):
            return [s for s in z.read(drill).splitlines() if not s.startswith(b';EasyEDA Pro Client v')]
        require_equal(commands(L.z),commands(R.z),drill)
    require_equal(json.loads(L.z.read('FlyingProbeTesting.json')),json.loads(R.z.read('FlyingProbeTesting.json')),'FlyingProbe')
    extras=['IPC-D-356A.ipc','PcbInfo.txt','Netlist.net','BOM.tsv','Placement.tsv']
    for f in extras:require_equal(*[stripped(d/f)for d in folders],f)
    logs=[json.loads(line)for line in (stage/C/'核验/agent.jsonl').read_text(encoding='utf8').splitlines()]
    start,end=map(datetime.datetime.fromisoformat,[j['created'],j['updated']])
    successful=[(l['tool'],l.get('input',{}).get('action',l.get('input',{}).get('stage','')))for l in logs if l['ok']]
    need(all(('run_editor',i)in successful for i in ['design','snapshot','reopen','illustrate']),'Missing native stage')
    return dict(verified=True,original=official,rebuild=fresh,layout=points,layers=checks,
                identical_outline=True,identical_drill_programs=True,identical_flying_probe=True,
                matching_data=extras,copper_layers=len(controls[0]['stackup']['layer_ids']),
                new_gerber_sha256=sha(folders[1]/'Gerber.zip'),original_gerber_sha256=sha(folders[0]/'Gerber.zip'),
                native=controls[0]['eda'],readback=controls[0]['readback'],nets=controls[0]['networks'],
                approved_steps=list(STAGES),start=j['created'],end=j['updated'],elapsed_including_pauses_s=int((end-start).total_seconds()),
                successful_calls=len(successful),failed_attempts=sum(not l['ok']for l in logs),can_order=False)
def report(labels,folder):
    rows=[]
    for tag in labels:
        cmd=[sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),'--one',tag]
        o=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,encoding='utf8')
        row=json.loads(o.stdout.splitlines()[-1])
        rows.append(row)
        print(tag,'passed',[(k,u['area_xor_mm2'])for k,u in row['layers'].items() if not u['exact_surface']])
    folder.mkdir(exist_ok=True,parents=True)
    dump(folder/'重建记录.json',rows)
    lines=['# 从空白工作副本重建', '',
           '每次均另取工程名，用本机 MCP 完成布局布线、生成原生工程、写入嘉立创专业版、保存、重开、检查和重新导出。用于核验复现性。制板仍以 [正式目录](../制板/README.md) 为准。原作定位板与已有结构、固件随副本复制，结构核查用到 R5 制板包的只读引用。实际布线重新计算，送入编辑器的原生文件和比对用光绘均在副本内新建。','',
           '| 对照 | 新工程 | 铜层 | 网络 | 走线 / 孔 | 完全同形的图层 | 最大对称差 mm² |','|---|---|---:|---:|---:|---:|---:|']
    for r in rows:
        u=r['layers'].values()
        lines.append('| %s | %s | %d | %d | %d / %d | %d / %d | %.9f |'%(r['original'],r['rebuild'],r['copper_layers'],r['nets'],r['readback']['LINE'],r['readback']['VIA'],sum(b['exact_surface']for b in u),len(u),max(b['area_xor_mm2']for b in u)))
    lines+=['','输入的器件位置、布局布线与固件接口文件逐字节一致。每组原工程和重建副本均在重开后通过原生 DRC，飞线为零。逐层解析 Gerber 的实际加减铜、两面阻焊、钢网和丝印。以双向 0.006 mm 包含作筛查上限，另对比轮廓与三份钻孔程序。飞针、贴片表、物料、IPC、网表和板信息的内容一致。','',
            '工程标识、打包时间、光圈编号和注释可不同，因此不以两个 ZIP 的哈希相等为判据。几何一致性仅指这一套解析器读出的图形，不能代替生产稿和实测。详见 [逐层面积、文件摘要和调用统计](重建记录.json)。','']
    (folder/'重建记录.md').write_text('\n'.join(lines),encoding='utf8')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Optimization disabled for validation')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('labels',type=tagcheck,nargs='+');ap.add_argument('--one',action='store_true')
    ap.add_argument('--record',action='store_true',help='Place the comparison report in 06/核验. Otherwise write only to _work.')
    o=ap.parse_args()
    if o.one:print(json.dumps(inspect(o.labels[0]),ensure_ascii=False))
    else:report(o.labels,HOME/C/'核验' if o.record else HOME/'_work/sgl/comparison')
