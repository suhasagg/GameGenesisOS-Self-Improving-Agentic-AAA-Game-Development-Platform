"""Unreal Editor-only greybox generator for a GameGenesisOS playable manifest.

Set GENESIS_GAME_JSON to a generated game.json and GENESIS_LEVEL_PATH to a fresh
/Game/... asset path; run via Unreal's editor Python environment. This deliberately
never replaces an existing level. Godot is the verified runtime; UE5 is a handoff.
"""
import json, math, os, re
from pathlib import Path
import unreal


def coordinate(x,z,y=0.0):
    # Godot meters, Y-up, negative Z forward -> UE centimeters, Z-up, X forward.
    return unreal.Vector(-float(z)*100,float(x)*100,float(y)*100)

def generate():
    source=Path(os.environ['GENESIS_GAME_JSON']).resolve()
    target=os.environ['GENESIS_LEVEL_PATH']
    if not re.fullmatch(r'/Game/[A-Za-z0-9_/]+',target) or target.endswith('/') or '//' in target:raise ValueError('GENESIS_LEVEL_PATH must be a fresh /Game/... asset path')
    if not source.is_file() or source.stat().st_size>2*1024*1024:raise ValueError('invalid manifest')
    data=json.loads(source.read_text())
    if data.get('schema')!='genesis.playable.v1' or len(data.get('props',[]))>100:raise ValueError('invalid manifest schema or prop budget')
    if unreal.EditorAssetLibrary.does_asset_exist(target):raise FileExistsError('refusing to overwrite existing map: '+target)
    level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not level.new_level(target):raise RuntimeError('could not create level')
    cube=unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube.Cube')
    if cube is None:raise RuntimeError('engine basic cube mesh not available')
    def box(label,x,z,y,w,d,h,angle=0,tags=()):
        actor=actors.spawn_actor_from_class(unreal.StaticMeshActor,coordinate(x,z,y),unreal.Rotator(yaw=math.degrees(angle)))
        if actor is None:raise RuntimeError('failed to spawn '+label)
        actor.set_actor_label(label);actor.static_mesh_component.set_static_mesh(cube);actor.set_actor_scale3d(unreal.Vector(d,w,h));actor.set_editor_property('tags',[unreal.Name(t) for t in tags]);return actor
    box('Genesis_WorldFloor',0,-30.5,-.27,20,87,.5,tags=('GenesisGeometry',))
    for side in (-1,1):box('Genesis_Boundary',side*9.85,-30.5,1,.3,87,2,tags=('GenesisCollision',))
    box('Genesis_Gate',0,-36,1.15,19.5,.45,2.3,tags=('GenesisGate',))
    for i,p in enumerate(data['props']):
        fields=[p.get(k) for k in ('x','z','width','depth','height','rotation')]
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in fields):raise ValueError('invalid prop transform')
        x,z,w,d,h,rotation=fields
        if not -10<=x<=10 or not -74<=z<=13 or not all(0<v<=10 for v in (w,d,h)):raise ValueError('out-of-bounds prop')
        box(f'Genesis_{i:03d}_{p["kind"]}',x,z,h/2,w,d,h,rotation,tags=('GenesisGeometry',str(p['zone'])))
    for name,p in data['markers'].items():
        box('Genesis_Marker_'+name,p[0],p[1],.5,.75,.75,1,tags=('GenesisObjective',name))
    for enemy in data['enemies']:
        box('Genesis_Enemy_'+enemy['id'],enemy['x'],enemy['z'],.8,.8,.8,.8,tags=('GenesisEnemy',enemy['id']))
    spawn=actors.spawn_actor_from_class(unreal.PlayerStart,coordinate(*data['spawn'],.95),unreal.Rotator())
    if spawn:spawn.set_actor_label('Genesis_PlayerStart')
    light=actors.spawn_actor_from_class(unreal.DirectionalLight,coordinate(0,-20,10),unreal.Rotator(pitch=-48,yaw=30))
    if light:light.set_actor_label('Genesis_Sun')
    if not level.save_current_level():raise RuntimeError('failed to save generated map')
    # Optional explicit original GLB import; Interchange/GLTF importer availability depends on the UE install.
    asset=os.environ.get('GENESIS_CHARACTER_GLB')
    if asset:
        p=Path(asset).resolve()
        if not p.is_file() or p.suffix.lower()!='.glb':raise ValueError('authorized local GLB required')
        import_root='/Game/Genesis/Imported_'+str(int(data['seed']))
        if unreal.EditorAssetLibrary.does_directory_exist(import_root):raise FileExistsError('refusing to overwrite existing imported asset directory')
        task=unreal.AssetImportTask();task.set_editor_property('filename',str(p));task.set_editor_property('destination_path',import_root);task.set_editor_property('automated',True);task.set_editor_property('replace_existing',False);task.set_editor_property('save',True)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        unreal.log('Genesis imported assets: '+str(task.get_editor_property('imported_object_paths')))
    unreal.log('Genesis generated level: '+target+'; objective tags are Blueprint handoff points, not compiled UE game logic.')

if __name__=='__main__':generate()
