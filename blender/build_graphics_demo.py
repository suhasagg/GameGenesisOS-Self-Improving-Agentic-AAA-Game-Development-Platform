"""Create a reproducible original PBR-lit scene for the graphics self-improvement smoke test."""
import bpy
import math
from mathutils import Vector
from pathlib import Path
import sys

args = sys.argv[sys.argv.index("--") + 1:]
dest = Path(args[0]).resolve()
if dest.exists():
    raise FileExistsError("fresh demo scene required")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.world = bpy.data.worlds.new("Twilight atmosphere")
scene.world.use_nodes = True
scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.12, .17, .23, 1)
scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .25

def material(name, color, roughness, metal=0, texture=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; links = m.node_tree.links; bsdf = n.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = roughness
    if texture:
        noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 16
        noise.inputs["Detail"].default_value = 5
        bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .36
        bump.inputs["Distance"].default_value = .1
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def cube(name, location, scale, mat, bevel=.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    o = bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    b=o.modifiers.new("Rounded stone edges", "BEVEL"); b.width=bevel; b.segments=3
    o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return o

stone=material("Weathered basalt",(.18,.205,.23),.69,texture=True)
metal=material("Brushed bronze",(.44,.21,.065),.22,.88,True)
ground=material("Wet slate",(.055,.075,.085),.28,texture=True)
cube("Reflective damp ground",(0,0,-.18),(20,20,.3),ground)
for loc,scale in [((-2,1,1.4),(.65,.8,2.8)),((2,1,1.4),(.65,.8,2.8)),((0,1,2.9),(4.6,.8,.55)),
                  ((0,0,.22),(1.75,1.65,.44)),((-2.5,2,.45),(1.1,1.2,.9)),((2.5,2,.5),(1.1,1.2,1))]:
    cube("Ancient ruin",loc,scale,stone)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=.55,location=(0,0,1.13))
o=bpy.context.object;o.name="Bronze signal relic";o.data.materials.append(metal)
for p in o.data.polygons:p.use_smooth=True
bpy.ops.mesh.primitive_torus_add(major_radius=.73,minor_radius=.055,location=(0,0,1.13),rotation=(math.pi/2,0,.12))
bpy.context.object.data.materials.append(metal)
def look(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
def area(name,loc,power,col,size):
    bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.name=name
    o.data.energy=power;o.data.color=col;o.data.shape="DISK";o.data.size=size
    look(o,(0,0,1))
area("Warm key",(-3,-2,4.5),780,(1,.72,.42),3)
area("Blue skylight",(3,-1,4),400,(.45,.66,1),4)
area("Rim",(0,4,3),950,(.45,.8,1),2.5)
bpy.ops.object.camera_add(location=(4.2,-7.3,3.1))
cam=bpy.context.object; cam.data.lens=48;look(cam,(0,.65,1.3));scene.camera=cam
scene.view_settings.view_transform="AgX"
scene.frame_set(1)
dest.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(dest))
