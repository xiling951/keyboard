"""Independently import exported STEP as solid models and check bindings and topology."""
from cad_kernel import *
from cad_sources import board_source
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE
from collections import Counter
import gc
OUT=HERE/'MCAD'
def load(v,kind):
    p=next(OUT.glob(('*-S-' if v=='S'else 'SG12L-')+'projectR5-'+('Assembly'if kind=='unit'else'StencilCheck')+'.step'))
    cfg,_,_=board_source(v)
    report=json.loads(p.with_suffix('.json').read_text('utf8'))
    assert all(item==report[k]for k,item in cfg.items())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==report['sha256']
    with p.with_suffix('.csv').open(encoding='utf-8-sig')as f:members=list(csv.reader(f))[1:]
    assert len(members)==report['instances']
    expected_vol=sum(float(z[4])for z in members)
    refs=set(z[1]for z in members);assert len(refs)==len(members)
    if kind=='unit':
        assert all(f'K{i:02}_cap'in refs and f'K{i:02}_socket'in refs for i in range(1,13))
        assert all(f'E{i}_shaft'in refs for i in range(1,5))
        assert all(f'J{i}_metal'in refs for i in [1,2,3])
    print('Read',p.name,flush=True)
    reader=STEPControl_Reader()
    assert reader.ReadFile(str(p))==IFSelect_RetDone
    assert reader.TransferRoots()>0
    shape=reader.OneShape();components=solids(shape)
    bb=bounds(shape);size=bb[3:]-bb[:3]
    print('Solids',len(components),'size',size,'position',bb,flush=True)
    assert len(components)==report['solids']
    if kind=='unit':assert max(abs(size-np.array([134.30,102.40,42.68])))<.004
    else:assert max(abs(size-np.array([125.70 if v=='C'else 99.90,93.8,1.85])))<.004
    errors=[];vol=0
    for i,a in enumerate(components):
        v0=volume(a);vol+=v0
        if v0<1e-7 or not BRepCheck_Analyzer(a).IsValid():
            errors.append([i,v0,bounds(a).tolist()])
    total=abs(vol-expected_vol)/expected_vol
    print('Errors',len(errors),errors[:6],'Volume',vol,'expected',expected_vol,'delta',total,flush=True)
    assert not errors and total<.00001
    with p.open('rt',encoding='ascii',errors='replace') as f:
        nas=style=0
        for row in f:
            nas+=int('NEXT_ASSEMBLY_USAGE_OCCURRENCE' in row)
            style+=int('STYLED_ITEM(' in row)
    assert nas>=len(members) and style>5
    output=dict(report,readback_solids=len(components),bounds=[round(q,6)for q in bb],extents=[round(q,6)for q in size],volume_mm3=round(vol,6),volume_relative_error=total,invalid_solids=errors,assembly_occurrences=nas,styles=style)
    p.with_suffix('.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
    print('PASS',p.name,'placed items',nas,'style calls',style,flush=True)
if __name__=='__main__':load(*sys.argv[1:])

