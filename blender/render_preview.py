"""Render a real facial deformation contact sheet as separate PNG views."""
import bpy,sys
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]; out=Path(args[0]).resolve();out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
for ob in bpy.data.objects:
    if ob.type=='MESH' and ob.data.shape_keys: ob.data.shape_keys.animation_data_clear()
scene.render.engine='CYCLES'; scene.cycles.samples=16;scene.cycles.use_denoising=False;scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.world.color=(.14,.14,.14)
def orient(obj, target):obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size;orient(o,(0,0,1.75))
area('warm key',(-2,-3,3),420,(1,.78,.58),2);area('blue fill',(2,-2,2.2),210,(.52,.73,1),2);area('rim',(0,1.8,2.8),450,(.55,.78,1),1.4)
bpy.ops.object.camera_add(location=(.33,-2.35,1.93));cam=bpy.context.object;orient(cam,(0,-.03,1.76));cam.data.lens=82;scene.camera=cam
try: scene.view_settings.view_transform='AgX'
except:pass
for mood,curve in [('neutral',{}),('joy',{'mouthSmileLeft':.9,'mouthSmileRight':.9,'eyeSquintLeft':.4,'eyeSquintRight':.4}),('surprise',{'browInnerUp':.75,'browOuterUpLeft':.8,'browOuterUpRight':.8,'eyeWideLeft':.8,'eyeWideRight':.8,'jawOpen':.9}),('anger',{'browDownLeft':.9,'browDownRight':.9,'eyeSquintLeft':.65,'eyeSquintRight':.65,'noseSneerLeft':.7,'noseSneerRight':.6})]:
    for ob in bpy.data.objects:
        if ob.type=='MESH' and ob.data.shape_keys:
            for k in list(ob.data.shape_keys.key_blocks)[1:]:k.value=curve.get(k.name,0.)
    scene.render.filepath=str(out/(mood+'.png'));bpy.ops.render.render(write_still=True)
