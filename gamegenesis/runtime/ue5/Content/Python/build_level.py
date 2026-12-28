"""UE 5.6 editor-only build step. Run in the generated C++ project, not system Python."""
import hashlib, json, math
from pathlib import Path
import unreal

ROOT = Path(unreal.Paths.project_dir()).resolve()
MAP = "/Game/Genesis/RelicSignal"
ASSETS = "/Game/Genesis/Imported"
LIB = unreal.EditorAssetLibrary

def pos(x,z,y=0):return unreal.Vector(-float(z)*100,float(x)*100,float(y)*100)
def tags(actor,*names):actor.set_editor_property("tags",[unreal.Name(n) for n in names])
def require(value,message):
    if value is None or value is False:raise RuntimeError(message)
    return value

def import_asset(role,entry,mesh_ops):
    if entry["kind"]=="native":
        obj=require(LIB.load_asset(entry["asset"]),"missing licensed native asset: "+entry["asset"])
    else:
        source=(ROOT/entry["file"]).resolve()
        if not source.is_relative_to(ROOT/"AssetSources"):raise ValueError("invalid asset source path")
        with source.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        if digest!=entry["metrics"]["sha256"]:raise ValueError("staged asset changed: "+role)
        task=unreal.AssetImportTask()
        for key,value in {"filename":str(source),"destination_path":ASSETS+"/"+role,
                          "automated":True,"replace_existing":False,"save":True}.items():task.set_editor_property(key,value)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        imported=[LIB.load_asset(str(p)) for p in task.get_editor_property("imported_object_paths")]
        cls=unreal.SkeletalMesh if role in ("hero","guide") else unreal.StaticMesh
        meshes=[a for a in imported if isinstance(a,cls)]
        if len(meshes)!=1:raise RuntimeError(f"{role}: expected exactly one {cls.__name__}, got {len(meshes)}")
        obj=meshes[0]
    if role not in ("hero","guide"):
        if not isinstance(obj,unreal.StaticMesh):raise TypeError("static mesh required: "+role)
        settings=mesh_ops.get_nanite_settings(obj)
        if entry["kind"]=="glb":
            settings.set_editor_property("enabled",True)
            mesh_ops.set_nanite_settings(obj,settings,True)
            require(LIB.save_loaded_asset(obj,False),"could not save Nanite settings")
        enabled=bool(mesh_ops.get_nanite_settings(obj).get_editor_property("enabled"))
        return obj,{"path":obj.get_path_name(),"type":"static","nanite_enabled":enabled}
    if not isinstance(obj,(unreal.SkeletalMesh,unreal.Blueprint)):raise TypeError("skeletal mesh or assembled character Blueprint required")
    if entry["rig"]=="metahuman" and not isinstance(obj,unreal.Blueprint):raise TypeError("MetaHuman must be an assembled Blueprint")
    return obj,{"path":obj.get_path_name(),"type":"skeletal" if isinstance(obj,unreal.SkeletalMesh) else "blueprint","rig":entry["rig"]}

def build():
    data=json.loads((ROOT/"Content/GenesisData/production.json").read_text(encoding="utf-8"))
    if data.get("schema")!="genesis.aaa.project.v1":raise ValueError("invalid production data")
    if LIB.does_asset_exist(MAP) or LIB.does_directory_exist(ASSETS):raise FileExistsError("use a fresh project/map; no overwrite")
    game=data["game"]; assets=data["assets"];strict=data["gate"]["strict"]
    if len(game["props"])>100 or not 1<=len(game["enemies"])<=4:raise ValueError("invalid scene bounds")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    meshes=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    imported={};report={}
    for role,entry in assets.items():
        imported[role],report[role]=import_asset(role,entry,meshes)
    if strict and any(r["type"]=="static" and not r["nanite_enabled"] for r in report.values()):
        raise RuntimeError("strict build requires Nanite enabled on static library assets")
    require(levels.new_level(MAP),"failed to create map")
    cube=require(LIB.load_asset("/Engine/BasicShapes/Cube.Cube"),"missing basic cube")
    sphere=require(LIB.load_asset("/Engine/BasicShapes/Sphere.Sphere"),"missing basic sphere")
    def spawn(cls,name,at,rot=None):
        a=require(actors.spawn_actor_from_class(cls,at,rot or unreal.Rotator()),"spawn failed "+name)
        a.set_actor_label(name);return a
    def mesh_actor(name,mesh,x,z,y,w,d,h,angle=0,collision=True,labels=(),movable=False,fit=False):
        vals=(x,z,y,w,d,h,angle)
        if any(not isinstance(a,(int,float)) or isinstance(a,bool) or not math.isfinite(a) for a in vals) or min(w,d,h)<=0:raise ValueError("bad transform")
        rot=unreal.Rotator(yaw=-math.degrees(angle))
        a=spawn(unreal.StaticMeshActor,name,pos(x,z,y),rot);c=a.static_mesh_component
        c.set_static_mesh(mesh)
        if movable:c.set_mobility(unreal.ComponentMobility.MOVABLE)
        if fit:
            b=mesh.get_bounds();e=b.box_extent
            if min(e.x,e.y,e.z)<.01:raise ValueError("degenerate mesh bounds: "+name)
            s=unreal.Vector(d*100/(2*e.x),w*100/(2*e.y),h*100/(2*e.z))
            # Remove mesh-origin offset in fitted axes, then rotate around Z.
            o=b.origin; theta=-angle
            ox=o.x*s.x;oy=o.y*s.y
            a.set_actor_location(pos(x,z,y)-unreal.Vector(ox*math.cos(theta)-oy*math.sin(theta),ox*math.sin(theta)+oy*math.cos(theta),o.z*s.z),False,False)
            a.set_actor_scale3d(s)
        else:a.set_actor_scale3d(unreal.Vector(d,w,h))
        c.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS if collision else unreal.CollisionEnabled.NO_COLLISION)
        tags(a,*labels);return a
    def block(role,name,x,z,y,w,d,h,a=0,solid=True,labels=()):
        # Gameplay collision uses the validated envelope, not arbitrary high-poly render mesh collision.
        proxy=mesh_actor(name+"_Collision",cube,x,z,y,w,d,h,a,solid,labels)
        if role in imported:
            proxy.set_actor_hidden_in_game(True)
            mesh_actor(name,imported[role],x,z,y,w,d,h,a,False,labels,fit=True)
        return proxy
    block("ground","WorldFloor",0,-30.5,-.27,20,87,.5)
    for zone in game["zones"]:
        block("road","Road_"+zone["id"],0,zone["z"],.005,8,25,.05,solid=False)
    for side in (-1,1):block("pillar","Boundary",side*9.85,-30.5,1,.3,87,2)
    for z in (13,-74):block("pillar","EndWall",0,z,1,20,.4,2)
    block("pillar","ClearanceGate",0,-36,1.15,19.5,.45,2.3,labels=("GenesisGate",))
    for i,p in enumerate(game["props"]):
        if not -10<=p["x"]<=10 or not -74<=p["z"]<=13 or not all(0<p[k]<=10 for k in ("width","depth","height")):raise ValueError("prop outside scene budget")
        block(p["kind"],f"Prop_{i:03d}",p["x"],p["z"],p["height"]/2,p["width"],p["depth"],p["height"],p["rotation"],p["collider"])
    for name,point in game["markers"].items():
        # Objective binding is a single actor; mesh may be shared by visually distinct markers.
        role="relic" if name=="relic" else ""
        asset=imported.get(role,sphere)
        mesh_actor("Objective_"+name,asset,point[0],point[1],.5,.75,.75,1,collision=False,labels=("GenesisObjective",name),fit=role in imported)
    for enemy in game["enemies"]:
        mesh_actor("Guardian_"+enemy["id"],imported.get("drone",sphere),enemy["x"],enemy["z"],.8,.93,.93,.72,
                   collision=True,labels=("GenesisEnemy",enemy["id"]),movable=True,fit="drone" in imported)
    def character(role,point,label):
        obj=imported.get(role)
        if obj is None:return None
        if isinstance(obj,unreal.Blueprint):
            cls=require(LIB.load_blueprint_class(data["assets"][role]["asset"]),"assembled Blueprint could not load")
            actor=spawn(cls,role,pos(point[0],point[1]))
        else:
            actor=spawn(unreal.SkeletalMeshActor,role,pos(point[0],point[1]))
            comp=actor.skeletal_mesh_component;comp.set_skeletal_mesh_asset(obj)
            entry=assets[role]
            if entry.get("anim_class"):
                comp.set_anim_instance_class(require(LIB.load_blueprint_class(entry["anim_class"]),"missing animation Blueprint"))
            elif entry.get("animation"):
                anim=require(LIB.load_asset(entry["animation"]),"missing animation sequence")
                comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                comp.override_animation_data(anim,True,True,0.,1.)
        names=[label]
        if assets[role]["rig"]=="canonical":names.append("GenesisCanonicalRig")
        tags(actor,*names);actor.set_actor_enable_collision(False)
        if role=="guide":actor.set_actor_rotation(unreal.Rotator(yaw=180),False)
        return actor
    character("hero",game["spawn"],"GenesisHeroVisual")
    g=game["markers"]["guide"];guide=character("guide",[g[0]+1.6,g[1]],"GenesisGuideVisual")
    if guide is None:
        mesh_actor("GuidePreview",sphere,g[0]+1.6,g[1],.9,.5,.5,1.8,collision=False,labels=("GenesisGuideVisual",))
    player=spawn(unreal.PlayerStart,"GenesisPlayerStart",pos(*game["spawn"],.95))
    sun=spawn(unreal.DirectionalLight,"Warm sun",pos(0,-20,10),unreal.Rotator(pitch=-48,yaw=30))
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity",6.0)
    sky=spawn(unreal.SkyLight,"Ambient sky",pos(0,-26,10))
    sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property("real_time_capture",True)
    spawn(unreal.SkyAtmosphere,"Atmosphere",pos(0,0,0))
    fog=spawn(unreal.ExponentialHeightFog,"Atmospheric fog",pos(0,0,0))
    fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density",.015)
    pp=spawn(unreal.PostProcessVolume,"Global post process",pos(0,0,0));pp.set_editor_property("unbound",True)
    require(levels.save_current_level(),"map save failed")
    (ROOT/"Saved").mkdir(exist_ok=True)
    (ROOT/"Saved/GenesisEditorReport.json").write_text(json.dumps({"schema":"genesis.aaa.editor.v1","map":MAP,"assets":report,"level_saved":True,"gameplay_verified":False,"photorealism_verified":False},indent=2))
    unreal.log("Genesis production map saved; run PIE and collect measured evidence.")
if __name__=="__main__":build()
