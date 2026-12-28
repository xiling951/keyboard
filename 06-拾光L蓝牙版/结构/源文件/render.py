"""Optional photoreal previews. Run with Blender Python bpy 4.5.x + numpy after scene.py.
python render.py C 01 03 05 [--quick]  or  python render.py S 02 04 06 [--quick]
"""
import os,math,time,json,sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent.parent
PRE=HERE/'预览'
TMP=HERE.parent.parent/'_work'/'sgl'/'mech'/'visual'
S=.01
args=sys.argv[1:];v=args[0];quick='--quick' in args
limited='--cpu-small' in args
output=Path(next((opt.partition('=')[2]for opt in args if opt.startswith('--output=')),TMP if quick else PRE))
output.mkdir(parents=True,exist_ok=True)
style=next((arg.split('=')[1]for arg in args if arg.startswith('--style=')),None)
prefix=v+'-'+(('photo'+style) if style else ('pink' if v=='C' else 'mint'))
src=np.load(TMP/(prefix+'.npz'))
data=json.loads((TMP/(prefix+'.json')).read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.render.threads_mode='FIXED'
scene.render.threads=4
if limited:
    scene.cycles.device='CPU'
    scene.cycles.use_auto_tile=True
    scene.cycles.tile_size=384
    scene.render.use_persistent_data=False
prefs=bpy.context.preferences.addons['cycles'].preferences
for typ in (()if limited else ('OPTIX','CUDA')):
    try:
        prefs.compute_device_type=typ;prefs.refresh_devices()
        selected=[d for d in prefs.devices if d.type==typ]
        if selected:
            for d in prefs.devices:d.use=d.type==typ
            scene.cycles.device='GPU';print('GPU',typ,selected[0].name,flush=True);break
    except Exception as e:print(e)
scene.cycles.samples=6 if quick else 36
scene.cycles.use_denoising=True
scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.035
scene.cycles.max_bounces=5
scene.cycles.diffuse_bounces=3
scene.cycles.glossy_bounces=3
scene.cycles.use_animated_seed=False
scene.cycles.seed=915
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.image_settings.compression=68
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.70
scene.world=bpy.data.worlds.new('Cloud')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.84,.9,1,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.23
def color(txt):
    def dec(c):return (c/255/12.92) if c<10 else ((c/255+.055)/1.055)**2.4
    return tuple(map(dec,bytes.fromhex(txt)))+(1.,)
def material(k,h):
    m=bpy.data.materials.new(k);m.use_nodes=True
    tree=m.node_tree;node=tree.nodes.new;link=tree.links.new
    base=tree.nodes.get('Principled BSDF')
    def val(key,v):base.inputs[key].default_value=v
    val('Base Color',color('61284b' if k=='text' else h));val('Roughness',.42)
    if k in ('metal','dial','shield','bronze','leg','copper','silver'):
        val('Metallic',.90);val('Roughness',.235 if k=='dial' else .26)
    if k=='dial':
        val('Anisotropic',.40) if 'Anisotropic' in base.inputs else None
        tangent=node('ShaderNodeTangent');tangent.direction_type='RADIAL';tangent.axis='Z'
        link(tangent.outputs[0],base.inputs['Tangent'])
    if k in ['knob','band','tag']:
        val('Metallic',.12);val('Coat Weight',.27);val('Coat Roughness',.22);val('Roughness',.32)
    if style in ('03','04') and k=='dial':
        val('Base Color',color('ffe4d8' if style=='03' else '9fd0dc'))
        val('Metallic',.23);val('Roughness',.28);val('Coat Weight',.33)
    if k=='pearl':
        val('Coat Weight',.47);val('Roughness',.29);val('Metallic',.25)
    if k=='ring':val('Roughness',.30)
    if k=='keys':
        val('Roughness',.36);val('Coat Weight',.055);val('Subsurface Weight',.042);val('Subsurface Scale',.0023)
    if k=='housing':
        val('Transmission Weight',.56);val('Roughness',.20)
    if k.startswith('glow'):
        val('Emission Color',color(h));val('Emission Strength',4.2)
    if k in ['keys','knob','tag','shell','ground','plate','dial','tray']:
        coord=node('ShaderNodeTexCoord')
        noise=node('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=510 if k!='ground' else 210
        noise.inputs['Detail'].default_value=2.6
        bump=node('ShaderNodeBump');bump.inputs['Strength'].default_value=.135 if k not in ['dial','ground'] else .065
        bump.inputs['Distance'].default_value=.00048 if k!='ground' else .0013
        link(coord.outputs['Object'],noise.inputs['Vector']);link(noise.outputs[0],bump.inputs['Height']);link(bump.outputs[0],base.inputs['Normal'])
        if (k in ('shell','tray','knob','tag') and v=='S') or (k in ('shell','tray') and style in ('00','02','04')):
            sep=node('ShaderNodeSeparateXYZ')
            link(coord.outputs['Generated'],sep.inputs[0])
            ramp=node('ShaderNodeValToRGB')
            link(sep.outputs[0],ramp.inputs[0])
            ramp.color_ramp.elements[0].position=.052;ramp.color_ramp.elements[1].position=.87
            ramp.color_ramp.elements[0].color=color({'shell':'59b3df','tray':'59b3df','knob':'67b6d2','tag':'f3ebcc'}[k])
            ramp.color_ramp.elements[1].color=color({'shell':'91dfc7','tray':'91dfc7','knob':'9fedd3','tag':'b8dfc2'}[k])
            if style in ('00','02'):
                ramp.color_ramp.elements[0].color=color('36d1c3')
                ramp.color_ramp.elements[1].color=color('ffd9cc')
                middle=ramp.color_ramp.elements.new(.53);middle.color=color('ffebe1')
            elif style=='04':
                ramp.color_ramp.elements[0].color=color('1d8ab0')
                ramp.color_ramp.elements[1].color=color('79c8bc')
            link(ramp.outputs[0],base.inputs['Base Color'])
    return m
mats={name:material(name,h)for name,h in data['materials'].items()}
grouped=[]
for key,g,name,mat in data['parts']:
    verts=src[key+'v']*S
    faces=src[key+'f']
    # Centre local transform for radial machining tangents and stable high precision.
    pos=(verts.max(axis=0)+verts.min(axis=0))/2
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata((verts-pos).tolist(),[],faces.tolist());mesh.update()
    mesh.materials.append(mats[mat])
    ob=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    ob.location=pos
    ob['group']=g
    # Keep engraved edges, fine knurl teeth and mark boundaries crisp.
    if mat not in ('text','mark','silk'):
        mesh.set_sharp_from_angle(angle=math.radians(34))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    if mat in ('shell','tray','dial','keys','tag','knob','band','metal','plate') and name not in ['垫高套','定位板']:
        be=ob.modifiers.new('Edge','BEVEL')
        be.width=S*(.045 if mat in ('dial','knob','keys','band') else .090)
        be.segments=2;be.limit_method='ANGLE';be.angle_limit=math.radians(42)
        be.use_clamp_overlap=True;be.harden_normals=True
        mod=ob.modifiers.new('Normals','WEIGHTED_NORMAL')
        mod.keep_sharp=True
    grouped.append((ob,g,Vector(pos)))
bpy.ops.mesh.primitive_plane_add(size=90,location=(.6,-.45,-.1411))
floor=bpy.context.object
floor.data.materials.append(material('ground','e4edeb' if v=='C' else 'efede0'))
def area(name,spot,target,size,energy,c=(1.,1.,1.)):
    b=bpy.data.lights.new(name,'AREA')
    b.energy=energy;b.color=c;b.shape='RECTANGLE';b.size=size[0];b.size_y=size[1]
    o=bpy.data.objects.new(name,b);scene.collection.objects.link(o)
    o.location=spot
    o.rotation_euler=(Vector(target)-Vector(spot)).to_track_quat('-Z','Y').to_euler()
    return o
aim=(.62,-.40,.0)
area('softbox',(-1.05,-.97,2.4),aim,(1.85,1.38),129,(1,.87,.79))
area('long strip',(1.3,1.1,1.35),aim,(2.30,.48),70,(.90,.96,1.0))
area('rim',(2.7,-.28,.7),aim,(2.45,.40),53,(.75,.9,1))
area('bounce',(.17,-2.3,.65),aim,(2.0,1.3),28,(1,.9,.82))
for i in range(12):
    b=bpy.data.lights.new('Under-key RGB','POINT');b.energy=.007;b.shadow_soft_size=.032
    b.color=[(.6,1.,.94),(1.,.56,.85),(.57,.84,1.)][i//4]
    o=bpy.data.objects.new('光',b);scene.collection.objects.link(o)
    o.location=((12.2+19.05*(i%4))*.01,-(9.55+19.05*(i//4)-6.5)*.01,.076)
cam=bpy.data.cameras.new('90 mm')
co=bpy.data.objects.new('Studio',cam);scene.collection.objects.link(co);scene.camera=co
def camera(target,vector,span,w,h,ortho=False):
    c=Vector(target)*S
    cam.type='ORTHO' if ortho else 'PERSP';cam.lens=86;cam.sensor_width=36;cam.ortho_scale=S*span
    co.location=c+Vector(vector).normalized()*((cam.lens/36)*S*span)
    co.rotation_euler=(c-co.location).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.resolution_percentage=42 if quick else 100
def shoot(mode):
    floor.hide_render=False
    for ob,g,pos in grouped:ob.location=pos;ob.hide_render=False
    if mode=='reference':
        if style in ('03','04'):
            from mathutils import Matrix
            camera((62,-46,5),(0,0,1),163,1814,2418,False)
            cam.lens=data['lens'];cam.sensor_fit='HORIZONTAL'
            co.rotation_euler=Matrix(data['R']).to_euler();co.location=Vector(data['centre'])*S
        elif style=='00':camera((63,-44,3),(-.40,-1,1.16),186,2268,1680)
        elif style=='02':camera((61,-44,2),(-.24,-1,.79),179,2268,1600)
        else:raise ValueError(style)
        name='对照'+style+'-选件装配'
    elif mode=='01':
        camera((63,-43,4),(-.43,-1,.99),182,2268,1680);name='01-樱花粉·键帽与旋钮'
    elif mode=='02':
        camera((62,-46,5),(0,0,1),162.5,2160,1620,True);co.rotation_euler=(0,0,0);name='02-薄荷蓝·俯视'
    elif mode=='03':
        camera((68,-45,4),(1.20,.59,.75),183,2268,1584);name='03-樱花粉·集成接口'
    elif mode=='04':
        camera((67,-47,4),(.63,-1.02,.85),193,2268,1620);name='04-薄荷蓝·正侧'
    elif mode in ['05','06']:
        for o,g,p in grouped:
            off={-1:-31,0:-21,1:1,2:24,3:42,4:68,5:92}[g]
            o.location=p+Vector((0,0,off*S))
        floor.location.z=-.50
        camera((63,-46,40),(-.53,-1,.59),228,2080,2280,True);name=mode+'-'+v+'版·拆解'
    elif mode=='07':
        for o,g,p in grouped:o.hide_render=g>=3 or o.name in ['可换铭牌','铭牌凹字','壳栓']
        camera((62,-45,0),(-.35,-.98,1.75),177,2160,1620);name='07-C版·定位板'
    elif mode in ('10','11','12','13'):
        for o,g,p in grouped:
            if mode=='10':
                o.hide_render=(g!=1)
            elif mode=='11':
                o.hide_render=(g!=1 or o.name.startswith('E') or o.name.startswith('J'))
            elif mode=='12':
                o.hide_render=(g!=1 or o.name.startswith('J'))
            else:
                o.hide_render=o.name!='定位板'
        if mode=='10':
            floor.hide_render=True
            camera((62,-46,-2),(0,0,-1),160,2160,1620,True);co.rotation_euler=(0,math.pi,0)
            area('under',(.0,-.61,-1.4),aim,(2.06,1.24),90,(1,.95,.85))
            name='10-C版·背面装配'
        elif mode=='11':
            camera((62,-46,0),(0,0,1),157,2160,1620,True);co.rotation_euler=(0,0,0)
            floor.hide_render=True;name='11-C版·正面贴装'
        elif mode=='12':
            camera((62,-45,2),(-.84,-.84,.73),186,2160,1620);name='12-C版·焊接编码器'
        elif mode=='13':
            camera((62,-46,3),(0,0,1),154,2160,1620,True);co.rotation_euler=(0,0,0)
            floor.hide_render=True
            name='13-C版·定位板加工'
    elif mode=='08':
        for o,g,p in grouped:o.hide_render=g!=1
        floor.hide_render=True
        camera((62,-46,-2),(0,0,-1),160,2160,1620,True);co.rotation_euler=(0,math.pi,0)
        area('under',(.0,-.61,-1.4),aim,(2.06,1.24),90,(1,.95,.85))
        name='08-S版·载架接线'
    elif mode=='09':
        camera((62,-44,6),(-.24,-.94,.94),172,2320,1660)
        for o in scene.objects:
            if o.type=='LIGHT':
                if o.data.type=='AREA':o.data.energy*=.125
                if o.data.type=='POINT':
                    o.data.energy=.69
                    o.location.z=.106
                    o.location.y+=.004
                    o.data.color=[(.15,.71,1.),(1.,.16,.44),(.65,.23,1.)][min(2,int((-o.location.y+.05)/.19))]
            # Approximate scattered light from the seven back LEDs through frosted PETG.
        for j,(x,y) in enumerate([(7.65,1.64),(41.15,1.65),(73.70,1.65),(120.64,68.35),(89.2,81.95),(82.1,49.35),(54.50,55.78)]):
            light=bpy.data.lights.new('背面散光','POINT');light.energy=.22;light.shadow_soft_size=.055
            light.color=(.13,.69,1.) if j<4 else (1.,.15,.47)
            o=bpy.data.objects.new('背面散光',light);scene.collection.objects.link(o);o.location=(x*S,-y*S,-.134)

        for j,(x,y) in enumerate([(94.34,38),(112.16,38),(95.90,78.4),(113.9,78.4)]):
            light=bpy.data.lights.new('灯孔','POINT');light.energy=.77;light.shadow_soft_size=.022
            light.color=(.31,.94,1.) if j<2 else (1.,.35,.61)
            o=bpy.data.objects.new('灯孔',light);scene.collection.objects.link(o);o.location=(x*S,-y*S,.111)
        scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.06
        name='09-樱花粉·灯光构想'
    else:raise ValueError(mode)
    if mode not in ['05','06']:floor.location.z=-.1411
    scene.render.filepath=str(output/(name+'.png'))
    print('Render',name,flush=True)
    if limited and not quick:
        # Screen-space borders overlap by 48 pixels on each side of the final
        # seam. Each result passes through Cycles/AgX and OIDN separately.
        # Only the central subarray of each tile belongs to the final frame.
        import tempfile
        from PIL import Image
        resolution=scene.render.resolution_x,scene.render.resolution_y
        width,height=resolution
        result=Image.new('RGB',resolution)
        scene.render.use_border=True;scene.render.use_crop_to_border=True
        scene.cycles.denoiser='OPENIMAGEDENOISE'
        if hasattr(scene.cycles,'denoising_use_gpu'):scene.cycles.denoising_use_gpu=False
        with tempfile.TemporaryDirectory(prefix='partial_')as cache:
            for row in range(2):
                for col in range(2):
                    x1=col*width//2;x2=x1+width//2;y1=row*height//2;y2=y1+height//2
                    l=max(0,x1-48);r=min(width,x2+48);b=max(0,y1-48);t=min(height,y2+48)
                    scene.render.border_min_x=(l+.05)/width if l else 0.
                    scene.render.border_max_x=(r+.05)/width if r<width else 1.
                    scene.render.border_min_y=(b+.05)/height if b else 0.
                    scene.render.border_max_y=(t+.05)/height if t<height else 1.
                    path=Path(cache)/f'Q{row}{col}.png';scene.render.filepath=str(path)
                    print('Subframe',row,col,l,b,r,t,flush=True)
                    bpy.ops.render.render(write_still=True)
                    with Image.open(path)as tile:
                        assert tile.size==(r-l,t-b),(tile.size,r-l,t-b)
                        result.paste(tile.crop((x1-l,t-y2,x2-l,t-y1)),(x1,height-y2))
        scene.render.use_border=False
        result.save(output/(name+'.png'),compress_level=7)
        result.close()
    else:bpy.ops.render.render(write_still=True)
for mode in args[1:]:
    if not mode.startswith('-'):shoot(mode)
print('Finished',prefix,flush=True)

