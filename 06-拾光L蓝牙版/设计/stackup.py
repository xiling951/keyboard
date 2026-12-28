"""G4 option. Same coordinates, components, outer routing and RF exclusion.
Use the physical Z order of 4.1.128 folder projects (mil), independent of layer number.
JLC04161H-7628 nominal copper and dielectric, not an impedance test.
"""
import json,os
FOUR=os.getenv('SG12L_STACK','two')=='7628'
STACK_NAME='JLC04161H-7628'
LAYERS=[(1,1000,.0350,None,None),(361,1001,.2104,'7628',4.4),
        (15,1002,.0152,None,None),(362,1003,1.065,'FR4',4.5),
        (16,1004,.0152,None,None),(363,1005,.2104,'7628',4.4),
        (2,9000,.0350,None,None)]
def phys(doc,enc):
    for pid,z,mm,name,dk in LAYERS:
        doc.put('LAYER_PHYS',dict(material=name,thickness=round(mm/.0254,6),permittivity=dk,lossTangent=0 if name else None,
                                  isKeepIsland=False if pid in (15,16)else True,zIndex=z),enc(['LAYER_PHYS',pid]))
def apply(doc,t,i,d,enc):
    if not FOUR or doc.t!='PCB':return False
    if t=='LAYER_PHYS':
        lid=json.loads(i)[1]
        if lid==1:phys(doc,enc)
        if lid in (1,361,2):return True
    if t=='LAYER':
        lid=json.loads(i)[1]
        if lid in (15,16):d.update(use=True,show=True,layerName='Inner'+str(lid-14))
        if lid==361:
            for num in range(3):
                doc.put('LAYER',{**d,'layerId':361+num,'layerName':'Dielectric'+str(num+1)},enc(['LAYER',361+num]))
            return True
    return False
def stack_info():
    return dict(copper_layers=4,stack_name=STACK_NAME,physical_mm=LAYERS,
                layer_names=['Top','Inner1 GND','Inner2 GND','Bottom'],mark='G4')if FOUR else dict(copper_layers=2)
