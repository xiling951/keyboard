"""Dependency-free inspection of AP214 evidence and correspondence to both print packages."""
import csv,json,hashlib,math,re
from cad_sources import ROOT,board_source
ROOT=ROOT/'结构';OUT=ROOT/'MCAD'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.reader(f))[1:]
def indexing(v,m,by,holes,located,bundle):
    data=json.loads((ROOT.parent/'电路'/v/'placement.json').read_text('utf-8-sig'))
    for ref,u in data['parts'].items():
        label=ref if not ref.startswith('K') else f"K{int(ref[1:]):02}"
        names=[k for k in by if k==label or k.startswith(label+'_')]
        status='装配'
        if v=='S' and ref=='H5':
            assert not names and any(abs(x-u['x'])<1e-6 and abs(y-u['y'])<1e-6 and w==h==2.3 for x,y,w,h in holes)
            names=[m[0][1]];status='仅有 Ø2.30 板孔，S 不装螺钉'
        elif ref.startswith('H'):status='套筒与螺钉'
        elif ref.startswith('TP') or ref in ('J4','J5','J6'):
            status='外露焊盘，无额外插座'
            pads=[p for p in data['pads'] if p['ref']==ref]
            assert len(pads)==len(names)
            for pad in pads:
                l,t,z,r,b,h=map(float,by[ref+'_land'+pad['pin']][5:])
                assert abs((l+r)/2-pad['x'])<1e-5 and abs((t+b)/2+pad['y'])<1e-5
                assert abs((r-l)-pad['w'])<1e-5 and abs((b-t)-pad['h'])<1e-5
                assert abs(h-z-.035)<1e-5
        assert names,ref
        if ref in names:
            l,t,z,r,b,h=map(float,by[ref][5:])
            assert l<=u['x']<=r and t<=-u['y']<=b,ref
            assert abs(h+1.6 if u['side'] else z)<1e-5,ref
        located.append([v,ref,u['value'],u['pkg'],('背' if u['side'] else '正') if not ref.startswith('H') else '通孔',
                round(u['x'],5),round(-u['y'],5),status,by[names[0]][0],' / '.join(names)])
    if v=='S':
        assert all(x in by for x in ('H1_screw','H2_screw','Left_hot_swap_bridge','K01_socket','K05_socket','K09_socket','L1_wired','L5_wired','L9_wired'))
        cable=rows(ROOT/'核验/S版分支裁线.csv')
        assert len(cable)==22 and sum(r[0]=='07_Wire_routes' for r in m)==28
        for index,(net,start,end,kind2,dist,cut,points) in enumerate(cable,1):
            ident=f'W{index:02}_{net}'
            assert ident in by and by[ident][3]=='1'
            pathpts=json.loads(points)
            for pin,point in [(start,pathpts[0]),(end,pathpts[-1])]:
                if pin.startswith('T-'):
                    row=by[pin.replace('.','_')]
                    p=list(map(float,row[5:]))
                    assert all(abs((a+b)/2-c)<1e-5 for a,b,c in zip(p,p[3:],(point[0],-point[1],point[2])))
                if pin.startswith('J'):
                    ref,n=pin.split('.')
                    pd=by[ref+'_land'+n]
                    assert abs(float(by[ident][10])-float(pd[7]))<1e-5 if net.startswith('SW') or net=='COL0' else abs(float(pd[7])+1.635)<1e-5
                    assert abs((float(pd[5])+float(pd[8]))/2-point[0])<1e-5
                    assert abs((float(pd[6])+float(pd[9]))/2+point[1])<1e-5
                    assert [q['net'] for q in data['pads']if q['ref']==ref and q['pin']==n]==[net]
            bundle.append([ident,net,start,end,kind2,dist,cut])
def verify(write=False):
    reports=[];match=[];ports=[];located=[];bundle=[]
    printpieces={row[0]:float(row[5])*1000 for row in rows(ROOT/'核验/零件体积与回读.csv')}
    for v in 'CS':
        src,holes,paste=board_source(v)
        for kind in ('Assembly','StencilCheck'):
            path=next(OUT.glob(('SG12L-'if v=='C'else'SG12L-S-')+'projectR5-'+kind+'.step'))
            log=json.loads(path.with_suffix('.json').read_text('utf8'))
            if not all(log[k]==val for k,val in src.items()):raise ValueError(path.name+' CAM verification identity changed')
            if digest(path)!=log['sha256']:raise ValueError(path.name+' SHA256 mismatch')
            with path.open('rb')as f:
                if b'10303 214'not in f.read(460):raise ValueError('AP214')
                f.seek(-64,2)
                if b'END-ISO-10303-21;'not in f.read():raise ValueError('Incomplete STEP')
            m=rows(path.with_suffix('.csv'))
            assert len(m)==log['instances'] and sum(int(row[3])for row in m)==log['readback_solids']==log['solids']
            assert log['invalid_solids']==[] and log['volume_relative_error']<1e-5
            assert math.isclose(sum(float(row[4])for row in m),log['volume_mm3'],rel_tol=1e-5)
            by={r[1]:r for r in m}
            assert len(by)==len(m)
            if kind=='StencilCheck':
                assert len(m)==1+len(paste['GTP'])+len(paste['GBP'])
                raw=[line for line in rows(ROOT.parent/'钢网'/v/'逐孔对照.csv') if int(line[-1])]
                consumed=[0]*len(raw)
                for k in ('GTP','GBP'):
                    for j,(x,y,w,h,r)in enumerate(paste[k],1):
                        a=by[f'{k}_{j:03}'];z=(0,.125)if k=='GTP'else(-1.725,-1.60)
                        assert max(abs(float(hh)-val)for hh,val in zip(a[5:],(x-w/2,-y-h/2,z[0],x+w/2,-y+h/2,z[1])))<.00001
                        hits=[i for i,row in enumerate(raw) if row[0]==k and abs(x-float(row[3]))<.00001 and abs(y+float(row[4]))<(float(row[6])/2 if int(row[-1])==2 else .00001)]
                        assert len(hits)==1,(k,j,x,y,hits)
                        idx=hits[0];row=raw[idx];consumed[idx]+=1
                        ports.append([v,a[1],row[1],row[2],row[-2],f'{consumed[idx]}/{row[-1]}',*[round(t,5)for t in [x,-y,w,h,r,*z]]])
                assert all(ct==int(row[-1])for ct,row in zip(consumed,raw))
            else:
                assert log['extents']==[134.3,102.4,42.68]
                indexing(v,m,by,holes,located,bundle)
                def bind(ref,file):
                    st=printpieces[file]
                    op=sum(float(by[n][4]) for n in ref.split('+'))
                    delta=100*(op/st-1.)
                    match.append([v,ref,file,round(st,3),round(op,3),round(delta,4)])
                    assert abs(delta)<(6 if 'E4_'in ref else 1.0),(ref,delta)
                for k,f in [('L_Frame','01-top-shell'),('Tray_USB_A_step_0p80','02-tray'),('Locator_Plate_1p50','03-plate-1p50')]:bind(k,f'{v}/{f}.stl')
                if v=='S':bind('Left_hot_swap_bridge','S/05-left-hot-swap.stl')
                for h in [r for r in by if r.startswith('H') and r.endswith('_sleeve')]:bind(h,v+'/04-spacer-3p50.stl')
                for i in [1,2,3]:bind('E%d_knob'%i,'旋钮/'+('E1-E2'if i<3 else'E3')+'.stl')
                bind('E4_ring+E4_grip_envelope','旋钮/E4.stl')
                color='樱花粉F区' if v=='C' else '薄荷数字区'
                for i in range(1,13):
                    file=next(k for k in printpieces if k.startswith(color+f'/K{i:02}-'))
                    bind(f'K{i:02}_cap',file)
                bind('Tag_removable',next(k for k in printpieces if k.startswith(color+'/badge')))
                assert len([r for r in match if r[0]==v])==29
            reports.append([v,kind,log['instances'],log['readback_solids'],*log['extents'],len(log['invalid_solids']),f"{log['volume_relative_error']:.3g}",log['sha256']])
    if write:
        for filename,data,names in [('位号与STEP实例',located,['板型','位号','标称','封装','器件面','CAD X mm','CAD Y mm','用途','分组','STEP 实例']),('S版线束与STEP实例',bundle,['STEP 实例','网络','起点','终点','类型','路线 mm','建议初裁 mm']),('钢网开口与STEP实例',ports,['版型','对位模型实例','位号','引脚','开口方案','窗序','X mm','Y mm','宽 mm','高 mm','圆角 mm','Zmin mm','Zmax mm']),('STEP回读',reports,['版型','类别','实例','实体','宽 mm','深 mm','高 mm','无效实体','体积相对差','STEP SHA256']),
            ('打印件与STEP体积',match,['版型','STEP 实例','加工件','STL 体积 mm³','STEP 体积 mm³','相对差 %'])]:
            with (ROOT/'核验'/(filename+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
                w=csv.writer(f);w.writerow(names);w.writerows(data)
    else:
        assert [[str(x)for x in row]for row in ports]==rows(ROOT/'核验/钢网开口与STEP实例.csv')
        assert [[str(x)for x in row]for row in located]==rows(ROOT/'核验/位号与STEP实例.csv')
        assert [[str(x)for x in row]for row in bundle]==rows(ROOT/'核验/S版线束与STEP实例.csv')
        saved=rows(ROOT/'核验/STEP回读.csv')
        assert [[str(x)for x in row]for row in reports]==saved
        assert [[str(x)for x in row]for row in match]==rows(ROOT/'核验/打印件与STEP体积.csv')
    print('PCB placement references',len(located),'S cable cuts',len(bundle))
    print('STEP and R5 bindings PASS',len(ports),'stencil pin mappings',len(reports),'files',len(match),'print matches',sum(r[3] for r in reports),'readback solids')
if __name__=='__main__':verify(write=True)
