"""Create original textured environment GLBs and a hash-pinned Genesis catalog.

blender -b --python blender/build_aaa_environment.py -- output/aaa-assets 512
Geometry and all texture texels are procedural; no source images or third-party assets.
"""
import bpy, hashlib, json, math, random, sys
from pathlib import Path
import numpy as np
from mathutils import Vector
args=sys.argv[sys.argv.index("--")+1:]
out=Path(args[0]).resolve();res=int(args[1]) if len(args)>1 else 512
if out.exists() or res not in (256,512,1024,2048):raise ValueError("fresh output and power-of-two texture size required")
out.mkdir(parents=True)
ROLES={"ground":(.31,.34,.29),"road":(.29,.31,.32),"crate":(.27,.21,.15),"barrel":(.25,.28,.29),"pillar":(.42,.41,.37),
       "lamp":(.18,.22,.23),"tree":(.25,.19,.1),"ruin":(.43,.42,.35),"rock":(.35,.37,.33),"drone":(.24,.28,.32),"relic":(.48,.33,.15)}
def image(name,arr,linear=False):
    a=np.clip(arr,0,1).astype(np.float32)
    im=bpy.data.images.new(name,width=res,height=res,alpha=True)
    if linear:im.colorspace_settings.name="Non-Color"
    im.pixels.foreach_set(a.reshape(-1));im.pack();return im
def material(role,color,seed):
    rng=np.random.default_rng(seed)
    grid=np.linspace(0,2*np.pi,res,endpoint=False)
    x,y=np.meshgrid(grid,grid)
    height=np.zeros((res,res))
    for f in (2,4,9,17,37,79):
        height+=(np.sin(x*f+y*(f//2+1)+rng.uniform(0,6.28))+np.cos(y*f-x*(f//3+1)+rng.uniform(0,6.28)))/(2.4*f**.55)
    height+=rng.normal(0,.035,height.shape)
    height=(height-height.min())/max(1e-6,height.max()-height.min())
    color_field=np.asarray(color)[None,None,:]*(.62+.72*height[:,:,None])
    rough=np.clip(.72+(height-.5)*.45,.24,.98)
    gx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*3
    gy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*3
    normal=np.stack((-gx,-gy,np.ones_like(gx)),axis=-1)
    normal=normal/np.linalg.norm(normal,axis=-1,keepdims=True)*.5+.5
    ones=np.ones((res,res,1));base=image(role+"_albedo",np.concatenate((color_field,ones),-1))
    nor=image(role+"_normal",np.concatenate((normal,ones),-1),True)
    rimg=image(role+"_roughness",np.concatenate((np.repeat(rough[:,:,None],3,axis=-1),ones),-1),True)
    m=bpy.data.materials.new(role+"_PBR");m.use_nodes=True;nodes=m.node_tree.nodes;links=m.node_tree.links;bs=nodes.get("Principled BSDF")
    for im,slot in [(base,"Base Color"),(rimg,"Roughness")]:
        n=nodes.new("ShaderNodeTexImage");n.image=im;links.new(n.outputs["Color"],bs.inputs[slot])
    nt=nodes.new("ShaderNodeTexImage");nt.image=nor;nm=nodes.new("ShaderNodeNormalMap");links.new(nt.outputs["Color"],nm.inputs["Color"]);links.new(nm.outputs["Normal"],bs.inputs["Normal"])
    bs.inputs["Metallic"].default_value=.65 if role in ("barrel","lamp","drone","relic") else .08
    return m
def finish(obj,mat,bevel=0):
    obj.data.materials.append(mat)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=obj.modifiers.new("Machined edges","BEVEL");mod.width=bevel;mod.segments=3
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj
def box(p,size,m,bevel=.025,rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p,rotation=(0,0,rot));o=bpy.context.object;o.scale=size;return finish(o,m,bevel)
def cyl(p,r,depth,m,verts=48,rotation=(0,0,0),bevel=.01):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=depth,location=p,rotation=rotation);return finish(bpy.context.object,m,bevel)
def rock(p,scale,m,rng,detail=4):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail,radius=1,location=p);o=bpy.context.object
    for v in o.data.vertices:
        c=v.co;factor=1+.12*math.sin(c.x*7+c.y*3)*math.cos(c.z*9)+rng.uniform(-.035,.035);c*=factor
    o.scale=scale;finish(o,m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def make(role,mat,rng):
    if role in ("ground","road"):
        box((0,0,-.12),(2,2,.24),mat,.035)
        if role=="ground":
            for i in range(36):rock((rng.uniform(-.88,.88),rng.uniform(-.88,.88),.005),(rng.uniform(.025,.09),rng.uniform(.02,.08),.025),mat,rng,2)
        else:
            for i in range(4):box((0,-.75+i*.5,.007),(1.99,.012,.014),mat,.003)
    elif role=="crate":
        box((0,0,0),(.86,.86,.86),mat,.06)
        for z in (-.45,.45):
            for x in (-.43,.43):box((x,0,z),(.09,.98,.1),mat);box((0,x,z),(.98,.09,.1),mat)
        for x in (-.43,.43):
            for y in (-.43,.43):box((x,y,0),(.09,.09,.85),mat)
        for x in (-.26,.26):box((x,-.45,0),(.08,.055,.78),mat)
    elif role=="barrel":
        cyl((0,0,0),.43,.95,mat,64)
        for z in (-.45,-.24,.24,.45):cyl((0,0,z),.472,.055,mat,64)
        cyl((.16,0,.49),.09,.035,mat,24)
    elif role in ("pillar","ruin"):
        for i in range(5 if role=="pillar" else 7):
            z=i*.20-.55;box((rng.uniform(-.035,.035),rng.uniform(-.035,.035),z),(.7-rng.uniform(0,.12),.69-rng.uniform(0,.12),.194),mat,.035,rng.uniform(-.12,.12))
        box((0,0,-.69),(.92,.92,.15),mat,.035)
        if role=="ruin":
            for i in range(7):rock((rng.uniform(-.4,.4),rng.uniform(-.4,.4),.68),(rng.uniform(.08,.16),.1,.09),mat,rng,3)
    elif role=="lamp":
        cyl((0,0,-.42),.23,.12,mat);cyl((0,0,.03),.06,.9,mat);cyl((0,0,.48),.23,.14,mat)
        for a in range(6):
            t=a*math.pi/3;cyl((math.cos(t)*.23,math.sin(t)*.23,.61),.022,.26,mat,12)
        cyl((0,0,.77),.28,.08,mat)
    elif role=="rock":
        rock((0,0,0),(.53,.43,.37),mat,rng,5)
        rock((.23,-.19,-.15),(.28,.28,.24),mat,rng,3)
    elif role=="tree":
        # Actual branch and leaf geometry. This is a stylized procedural tree, not scanned vegetation.
        cyl((0,0,-.16),.12,1.2,mat)
        for i in range(7):
            t=i*2.399;v=Vector((math.cos(t)*.42,math.sin(t)*.42,.40));a=Vector((0,0,.18));b=a+v;mid=(a+b)/2
            ob=cyl(mid,.042,v.length,mat,16);ob.rotation_euler=v.to_track_quat("Z","Y").to_euler()
            rock(b,(.27,.25,.28),mat,rng,3)
        rock((0,0,.84),(.32,.32,.32),mat,rng,3)
    elif role=="drone":
        rock((0,0,0),(.42,.33,.27),mat,rng,4)
        for x in (-.47,.47):cyl((x,0,0),.21,.11,mat,48);box((x/2,0,0),(.4,.11,.09),mat)
        cyl((0,-.31,.01),.15,.10,mat,48,rotation=(math.pi/2,0,0))
    elif role=="relic":
        for z,r in [(-.35,.32),(-.25,.2),(.12,.17),(.35,.26)]:cyl((0,0,z),r,.17,mat,12)
        rock((0,0,0),(.21,.21,.45),mat,rng,4)
    else:raise ValueError(role)
catalog=[]
for i,(role,color) in enumerate(ROLES.items()):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=material(role,color,971+i);make(role,mat,random.Random(971+i))
    bpy.ops.object.select_all(action="SELECT");bpy.context.view_layer.objects.active=bpy.context.selected_objects[0];bpy.ops.object.join()
    ob=bpy.context.object;ob.name=role; bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY",center="BOUNDS")
    ob.location=(0,0,0)
    file=out/(role+".glb")
    bpy.ops.export_scene.gltf(filepath=str(file),export_format="GLB",export_apply=True,export_yup=True,export_animations=False)
    sha=hashlib.sha256(file.read_bytes()).hexdigest()
    catalog.append({"role":role,"kind":"glb","path":file.name,"sha256":sha,"approved":True,"license":"Original procedural geometry and textures generated by GameGenesisOS"})
(out/"catalog.json").write_text(json.dumps({"schema":"genesis.aaa.catalog.v1","assets":catalog},indent=2))
print("GENESIS_AAA_ASSETS",len(catalog),out)
