"""Pack the exact scene meshes into one offline WebGL2 page. No JS dependencies."""
from pathlib import Path
import struct,json,gzip,base64,sys
import numpy as np
HERE=Path(__file__).resolve().parent.parent
SRC=HERE.parent.parent/'_work'/'sgl'/'mech'/'visual'
def pack(prefix):
    doc=json.loads((SRC/(prefix+'.json')).read_text(encoding='utf-8'))
    data=np.load(SRC/(prefix+'.npz'))
    chunks=[];parts=[]
    for i,(key,g,name,mat)in enumerate(doc['parts']):
        points=data[key+'v'].astype(np.float64)
        tri=points[data[key+'f']]
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm=np.linalg.norm(normal,axis=1)
        normal=normal/np.maximum(norm,1e-18)[:,None]
        a=np.zeros((len(tri)*3,16),dtype=np.uint8)
        # 6 bytes positions, 3 normal, group, RGB, finish, object id and padding.
        a[:,:6]=np.rint(tri.reshape(-1,3)*160).astype('<i2').view(np.uint8)
        a[:,6:9]=np.repeat(np.rint(normal*127).astype(np.int8).view(np.uint8),3,axis=0)
        a[:,9]=g+1
        a[:,10:13]=list(bytes.fromhex(doc['materials'][mat]))
        a[:,13]=1 if mat in ('bronze','metal','shield','dial','leg') else 2 if prefix[0]=='S' and mat in ('shell','tray','knob') else 3 if mat.startswith('glow') else 0
        a[:,14]=i+1
        parts.append([name,g+1,*np.round(points.min(axis=0),3),*np.round(points.max(axis=0),3)])
        assert np.max(abs(points))<190
        chunks.append(a)
    assert len(parts)<255
    raw=b''.join(a.tobytes()for a in chunks)
    compressed=gzip.compress(raw,compresslevel=6,mtime=0)
    assert gzip.decompress(compressed)==raw
    print(prefix,len(parts),'meshes',len(raw)//48,'faces',len(compressed),'bytes',flush=True)
    return base64.b64encode(compressed).decode(),parts
def run():
    ui=(Path(__file__).parent/'assembly_ui.html.in').read_text(encoding='utf-8-sig')
    entries={}
    for v,p in [('C','C-pink'),('S','S-mint')]:
        text,entries[v]=pack(p)
        ui=ui.replace('PACKED_'+v+'_DATA',text)
    ui=ui.replace('PART_DICTIONARY',json.dumps(entries,ensure_ascii=False,separators=(',',':')))
    assert 'PACKED_' not in ui and 'http:' not in ui and 'https:' not in ui and 'fetch(' not in ui
    (HERE/'装配透视.html').write_text(ui,encoding='utf-8')
if __name__=='__main__':run()
