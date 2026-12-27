"""Original, procedural 3D character preview; run using Blender 4.3+.
blender -b -t 4 --python blender/build_character.py -- output/hero.glb [face-track.json]
Not a scan or a MetaHuman. Deliberately provides an openly reproducible rig preview.
"""
import bpy, math, sys, json
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi, exp
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['output/hero.glb']
path=Path(args[0]).resolve(); path.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)

def mat(name,color,rough=.45,metal=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*color,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
skin=mat('Warm skin / preview',(.42,.21,.12),.43); skin.node_tree.nodes.get('Principled BSDF').inputs['Subsurface Weight'].default_value=.075
lip=mat('Muted lip',(.26,.065,.055),.47); sclera=mat('Sclera',(.7,.68,.61),.31); iris=mat('Hazel iris',(.18,.26,.15),.25); dark=mat('Pupil, brows, hair',(.018,.013,.011),.47); cloth=mat('Charcoal woven field suit',(.045,.062,.068),.68); armor=mat('Ceramic alloy',(.105,.15,.16),.33,.55); orange=mat('Copper trim',(.52,.19,.055),.32,.5); black=mat('Mouth interior',(.035,.006,.009),.7)

def ell(name,loc,scale,m,segments=32,rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=loc); ob=bpy.context.object; ob.name=name; ob.scale=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); ob.data.materials.append(m)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def keys(ob, transforms):
    ob.shape_key_add(name='Basis')
    for name,fun in transforms.items():
        key=ob.shape_key_add(name=name)
        for i,v in enumerate(ob.data.vertices): key.data[i].co=fun(v.co.copy())
    return ob

def shift(dx=0,dy=0,dz=0): return lambda v: v+Vector((dx,dy,dz))

def tube(name,pts,radius,material):
    cr=bpy.data.curves.new(name,'CURVE'); cr.dimensions='3D'; cr.resolution_u=12; cr.bevel_depth=radius; cr.bevel_resolution=4
    spline=cr.splines.new('BEZIER'); spline.bezier_points.add(len(pts)-1)
    for p,co in zip(spline.bezier_points,pts):p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    bpy.ops.object.select_all(action='DESELECT');ob=bpy.data.objects.new(name,cr);bpy.context.collection.objects.link(ob);ob.data.materials.append(material);bpy.context.view_layer.objects.active=ob;ob.select_set(True); bpy.ops.object.convert(target='MESH');ob.select_set(False);return ob

# Face points forward along -Y. A dense elliptical mesh with localized anatomical volumes.
head=ell('Aster / head surface',(0,0,1.82),(.245,.214,.32),skin,64,48)
for v in head.data.vertices:
    x,y,z=v.co; front=max(0,-y/.214)**2; chin=max(0,-z/.32)
    v.co.x*=1-.25*chin**1.6
    # Nose bridge, cheekbones and chin, plus shallow eye sockets.
    bump=.065*exp(-(x/.057)**2-((z+.015)/.073)**2)+.027*exp(-(x/.10)**2-((z+.222)/.045)**2)
    cheeks=.022*(exp(-((x-.12)/.06)**2)+exp(-((x+.12)/.06)**2))*exp(-((z+.045)/.085)**2)
    sockets=.027*(exp(-((x-.105)/.05)**2)+exp(-((x+.105)/.05)**2))*exp(-((z-.074)/.045)**2)
    v.co.y-=(bump+cheeks-sockets)*front

def deform(kind,side=None):
    def f(v):
        x,y,z=v; front=max(0,-y/.22)**2; low=exp(-((z+.20)/.13)**2); cheek=exp(-((z+.06)/.075)**2); sideweight=1 if side is None else max(0,min(1,(side*x+.03)/.10)); w=front*sideweight
        if kind=='jaw':v.z-=.065*low*front; v.y-=.018*low*front
        elif kind=='smile':v.z+=.025*cheek*w;v.y-=.012*cheek*w
        elif kind=='frown':v.z-=.018*cheek*w
        elif kind=='sneer':v.y-=.017*exp(-((z+.025)/.045)**2)*w
        elif kind=='brow':v.z+=.022*exp(-((z-.145)/.08)**2)*w
        return v
    return f
keys(head,{'jawOpen':deform('jaw'),'mouthSmileLeft':deform('smile',-1),'mouthSmileRight':deform('smile',1),'mouthFrownLeft':deform('frown',-1),'mouthFrownRight':deform('frown',1),'noseSneerLeft':deform('sneer',-1),'noseSneerRight':deform('sneer',1),'browInnerUp':deform('brow')})
# Mouth opening on actual separate mesh, lip geometry and expression controls.
mouth=ell('Mouth cavity',(0,-.182,1.675),(.079,.016,.009),black)
keys(mouth,{'jawOpen':lambda v:Vector((v.x,v.y,v.z*4-.024)),'mouthPucker':lambda v:Vector((v.x*.55,v.y-.014,v.z))})
for upper in (True,False):
    z=1.683 if upper else 1.669; mid=z+(.008 if upper else -.006)
    ob=tube('Upper lip' if upper else 'Lower lip',[(-.079,-.162,z),(-.04,-.190,mid),(0,-.198,z),(.04,-.190,mid),(.079,-.162,z)],.009 if upper else .012,lip)
    def corner(side,up): return lambda v:Vector((v.x,v.y,v.z+(max(0,min(1,side*v.x/.079))*.025*(1 if up else -1))))
    trans={'mouthSmileLeft':corner(-1,True),'mouthSmileRight':corner(1,True),'mouthFrownLeft':corner(-1,False),'mouthFrownRight':corner(1,False),'mouthPucker':lambda v:Vector((v.x*.57,v.y-.016,v.z)),'mouthStretchLeft':lambda v:Vector((v.x-(.015 if v.x<0 else 0),v.y,v.z)),'mouthStretchRight':lambda v:Vector((v.x+(.015 if v.x>0 else 0),v.y,v.z))}
    if not upper: trans['jawOpen']=shift(dz=-.055);trans['mouthClose']=shift(dz=.007)
    keys(ob,trans)
for sign,label in [(-1,'Left'),(1,'Right')]:
    x=sign*.105
    eye=ell(label+' eye',(x,-.182,1.892),(.046,.026,.026),sclera)
    # Blink is deforming eyelids/eyeball preview, not a production optical rig.
    keys(eye,{'eyeBlink'+label:lambda v:Vector((v.x,v.y,v.z*.06)),'eyeWide'+label:lambda v:Vector((v.x,v.y,v.z*1.25)),'eyeSquint'+label:lambda v:Vector((v.x,v.y,v.z*.55))})
    for name,y,r,m in [(' iris',-.207,.018,iris),(' pupil',-.214,.008,dark)]:
        ob=ell(label+name,(x,y,1.892),(r,.006,r),m)
        keys(ob,{'eyeBlink'+label:lambda v:Vector((v.x,v.y,v.z*.03)),'eyeLookUp'+label:shift(dz=.012),'eyeLookDown'+label:shift(dz=-.012),'eyeLookIn'+label:shift(dx=-sign*.013),'eyeLookOut'+label:shift(dx=sign*.013),'eyeSquint'+label:lambda v:Vector((v.x,v.y,v.z*.55))})
    brow=tube(label+' brow',[(x-.048,-.174,1.945),(x,-.193,1.963),(x+.048,-.174,1.948)],.009,dark)
    keys(brow,{'browDown'+label:shift(dz=-.025),'browOuterUp'+label:shift(dz=.03),'browInnerUp':shift(dz=.026)})
    ell(label+' ear',(sign*.227,.003,1.84),(.038,.051,.077),skin)
# Sculpted layered outfit and body silhouette; not a skinned body rig.
ell('Neck',(0,0,1.52),(.105,.10,.18),skin)
ell('Tactical chest',(0,.015,1.23),(.34,.19,.34),cloth);ell('Waist',(0,.015,.92),(.235,.145,.18),cloth);ell('Hip armor',(0,.025,.76),(.255,.15,.17),armor)
for side in (-1,1):
    ell('Shoulder plate', (side*.29,.01,1.35),(.16,.18,.16),armor)
    ell('Upper arm',(side*.39,.0,1.13),(.092,.105,.23),cloth);ell('Forearm',(side*.42,-.015,.86),(.075,.083,.18),armor);ell('Glove',(side*.42,-.018,.65),(.07,.055,.095),cloth)
    ell('Thigh',(side*.135,.018,.53),(.13,.14,.26),cloth);ell('Knee guard',(side*.135,-.07,.33),(.117,.092,.11),armor);ell('Shin',(side*.135,.01,.20),(.09,.10,.20),cloth);ell('Boot',(side*.135,-.045,.065),(.105,.16,.075),armor)
    ell('Chest accent',(side*.15,-.162,1.27),(.12,.018,.10),orange)
ell('Belt',(0,-.02,.82),(.255,.151,.055),armor);ell('Belt buckle',(0,-.165,.82),(.06,.023,.043),orange)
# Hair as original close-cropped sculpt shell with layered ridges.
hair=ell('Hair cap',(0,.035,2.045),(.235,.185,.115),dark,48,24)
for i in range(9):
    x=(i-4)*.041;ell('Hair sculpt lock',(x,-.052,2.103-abs(x)*.3),(.035,.11,.045),dark,20,12)
# A lightweight skeletal hierarchy. Preview skin is rigid segment weighting, not a production deformation rig.
bpy.ops.object.select_all(action='DESELECT')
arm_data=bpy.data.armatures.new('GenesisSkeleton'); rig=bpy.data.objects.new('GenesisSkeleton',arm_data); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; rig.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
def bone(name,a,b,parent=None):
    ob=arm_data.edit_bones.new(name);ob.head=a;ob.tail=b
    if parent:ob.parent=arm_data.edit_bones[parent]
bone('root',(0,0,0),(0,0,.15));bone('pelvis',(0,0,.70),(0,0,.94),'root');bone('spine',(0,0,.94),(0,0,1.40),'pelvis');bone('neck',(0,0,1.40),(0,0,1.62),'spine');bone('head',(0,0,1.62),(0,0,2.14),'neck')
for side,label in [(-1,'L'),(1,'R')]:
    bone('upper_arm_'+label,(side*.29,0,1.36),(side*.40,0,.98),'spine');bone('forearm_'+label,(side*.40,0,.98),(side*.42,0,.72),'upper_arm_'+label);bone('hand_'+label,(side*.42,0,.72),(side*.42,0,.57),'forearm_'+label)
    bone('thigh_'+label,(side*.135,0,.75),(side*.135,0,.35),'pelvis');bone('shin_'+label,(side*.135,0,.35),(side*.135,0,.12),'thigh_'+label);bone('foot_'+label,(side*.135,0,.12),(side*.135,-.13,.06),'shin_'+label)
bpy.ops.object.mode_set(mode='OBJECT')
for ob in list(bpy.context.scene.objects):
    if ob.type!='MESH': continue
    n=ob.name; side='L' if ob.location.x<0 else 'R'
    if n.startswith(('Shoulder plate','Upper arm')): target='upper_arm_'+side
    elif n.startswith('Forearm'):target='forearm_'+side
    elif n.startswith('Glove'):target='hand_'+side
    elif n.startswith('Thigh'):target='thigh_'+side
    elif n.startswith(('Knee guard','Shin')):target='shin_'+side
    elif n.startswith('Boot'):target='foot_'+side
    elif n.startswith(('Waist','Hip armor','Belt')):target='pelvis'
    elif n.startswith(('Tactical chest','Chest accent')):target='spine'
    elif n.startswith('Neck'):target='neck'
    else: target='head'
    group=ob.vertex_groups.new(name=target);group.add(list(range(len(ob.data.vertices))),1.0,'REPLACE');mod=ob.modifiers.new('Genesis skin','ARMATURE');mod.object=rig

# Export geometry before stage lighting so the GLB contains only character.
if len(args)>1:
    track=json.loads(Path(args[1]).read_text())['frames']; scene=bpy.context.scene; scene.render.fps=60
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH' or not ob.data.shape_keys: continue
        for frame in track:
            f=1+round(frame['time_ms']*.06)
            for key in list(ob.data.shape_keys.key_blocks)[1:]:
                key.value=frame['weights'].get(key.name,0.);key.keyframe_insert(data_path='value',frame=f)
    scene.frame_end=1+round(track[-1]['time_ms']*.06);scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix('.blend')))
bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_morph=True,export_animations=True)
all_shapes=sorted({k.name for ob in bpy.data.objects if ob.type=='MESH' and ob.data.shape_keys for k in ob.data.shape_keys.key_blocks if k.name!='Basis'})
metrics={'asset':'Aster original procedural preview','morph_channels':all_shapes,'triangles':sum(len(p.vertices)-2 for ob in bpy.data.objects if ob.type=='MESH' for p in ob.data.polygons),'note':'partial preview rig; use licensed 52-channel rig for high-fidelity production'}
path.with_suffix('.json').write_text(json.dumps(metrics,indent=2)); print('GENESIS_ASSET',json.dumps(metrics))
