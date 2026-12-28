"""Independent identity and geometry checks for the two native document types."""
import json,collections,hashlib,math,csv
from pathlib import Path

def uid(name,ref):
    return hashlib.sha256(json.dumps([name,'uid',ref],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:16]

def schematic(layout,data,q):
    pages=data['pages']
    target={r:uid(layout['name'],r)for r in layout['parts']}
    pairs=[(r,key) for page in pages for r,key,_,_ in page['components']]
    comps=data['netlist']['components']
    errors=[]
    if len(pages)!=8 or len(set(page['id'] for page in pages))!=8:errors.append('Expected 8 distinct sheets')
    if any(page['over']['overlaps']or page['over']['uncheckedComponents']or page['over']['checkedCount']!=page['count']or page['over']['pageUuid']!=page['id'] for page in pages):errors.append('Incomplete schematic overlap check')
    if sorted(pairs)!=sorted(target.items()):errors.append('Sheet / PCB component IDs or references differ')
    # Physical NPTH mounts have no logical pin.
    known={(p['ref'],p['pin'],p['net'])for p in layout['pads'] if p['plated']}
    found={(r['props']['Designator'],k,p.get('net',''))for r in comps.values() for k,p in r['pinInfoMap'].items()}
    if found!=known:errors.append('Native schematic netlist differs from intended pad netlist')
    if any(target.get(r['props']['Designator'])!=key for key,r in comps.items()):errors.append('Logical netlist component ID mismatch')
    if not (data['ok'] and data['strict'] is True and data['issues']==[]):errors.append('Native strict check reported warnings or errors')
    rec=dict(ok=not errors,pages=len(pages),components=len(pairs),logical_pins=len(known),all_ids_checked=len(target),
             missing=sorted(known-found),unexpected=sorted(found-known),errors=errors)
    with (q/'原理图引脚回读.csv').open('w',encoding='utf-8-sig',newline='')as fp:
        w=csv.writer(fp)
        w.writerow(['位号','引脚','网络','唯一标识','嘉立创网表命中'])
        for r,p,n in sorted(known):w.writerow([r,p,n,target[r],(r,p,n)in found])
    (q/'sch-compare.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
    return rec

def routes(layout,out,errors):
    """Check copper primitives by layer, net, width and centreline. Ignore line segmentation by the editor."""
    import shapely as sh
    want=collections.defaultdict(list);got=collections.defaultdict(list)
    scale=.0254
    # The native editor removes redundant narrower segments completely covered by a wider segment.
    # Do not relax net, layer or width checks on the effective path.
    groups=collections.defaultdict(list)
    for n,z,w,x,y,u,v in layout['tracks']:groups[n,z].append((w,sh.LineString([(x,y),(u,v)])))
    redundant=[]
    for (n,z),items in groups.items():
        widths={w for w,g in items}
        for w,g in items:
            if w<max(widths)and any(h>w and t.covers(g) for h,t in items):
                redundant.append([n,z,w,*g.coords]);continue
            want[n,z,round(w,4)].append(list(g.coords))
    for n,layer,w,x,y,u,v in out['lines']:
        got[n,layer-1,round(w*scale,4)].append(((x*scale,-y*scale),(u*scale,-v*scale)))
    worst=0;missing=[];equivalent=[];nontrivial=0
    for k in sorted(set(want)|set(got)):
        A=want[k]; B=got[k]
        if not A or not B:
            errors.append('Absent/unexpected trace group '+str(k));missing.append(k);continue
        a=sh.MultiLineString(A);b=sh.MultiLineString(B)
        delta=sh.hausdorff_distance(a,b,densify=.25)
        if delta>.002 or not sh.covers(a.buffer(.002),b) or not sh.covers(b.buffer(.002),a):
            # Pro can coalesce partly overlapping traces of the same net, especially at a grounded EP.
            # Both missing AND added copper must lie within a wider same-net, same-layer trace.
            def metal(table):
                return sh.union_all([sh.MultiLineString(items).buffer(w/2,quad_segs=32)for (n,z,w),items in table.items() if items and (n,z)==k[:2]])
            left,right=metal(want),metal(got)
            if left.buffer(.002).covers(right) and right.buffer(.002).covers(left):
                equivalent.append(dict(net=k[0],side=k[1],width_mm=k[2],split_delta_mm=round(float(delta),7),
                                       copper_xor_mm2=round(left.symmetric_difference(right).area,6)))
            else:
                errors.append('Trace centreline '+str(k)+f' delta {delta:.5f} mm')
                nontrivial+=1
        else:worst=max(worst,delta)
    # Preserve multiplicities. Key by rounded data, independent of editor ordering.
    def norm(n,x,y,d,h):return (n,round(x,4),round(y,4),round(d,4),round(h,4))
    # 4.1.128 getters round via diameters to tenths of a mil. Do not round drill CAM results.
    ideal=collections.Counter(norm(n,x,y,round(d/scale,1),round(h/scale,1))for n,x,y,d,h in layout['vias'])
    real=collections.Counter(norm(n,x*scale,-y*scale,round(d,1),round(h,1))for n,x,y,d,h in out['vias'])
    if ideal!=real:errors.append('Via geometry/net mismatch '+str(list((ideal-real).keys())[:2]))
    return dict(fully_covered_segments=redundant,via_diameter_resolution_mil=0.1,planned_lines=len(layout['tracks']),native_lines=len(out['lines']),width_groups=len(want),
                max_centerline_error_mm=round(float(worst),7),coalesced=equivalent,unequal_groups=nontrivial,missing_groups=missing,via_count=len(out['vias']))
