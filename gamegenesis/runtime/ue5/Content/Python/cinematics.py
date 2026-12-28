"""UE5.6 Sequencer shot creation; use Movie Render Queue to render created sequence."""
import math, json
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve()
MAP="/Game/Genesis/RelicSignal"
SEQUENCE="/Game/Genesis/RelicSignalCinematic"
def run():
    lib=unreal.EditorAssetLibrary
    if lib.does_asset_exist(SEQUENCE):raise FileExistsError(SEQUENCE)
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.load_level(MAP):raise RuntimeError("build level first")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sequence=unreal.AssetToolsHelpers.get_asset_tools().create_asset("RelicSignalCinematic","/Game/Genesis",unreal.LevelSequence,unreal.LevelSequenceFactoryNew())
    if not sequence:raise RuntimeError("sequence creation failed")
    sequence.set_display_rate(unreal.FrameRate(30,1))
    sequence.set_playback_start(0);sequence.set_playback_end(450)
    cuts=sequence.add_track(unreal.MovieSceneCameraCutTrack)
    # Three shots, transform keys at each shot boundary; actual generated map and guide actor.
    specs=[
        ("Arrival",0,150,( -850,-900,480),(-250,-550,300),(550,0,120),35.),
        ("Guide",150,300,(2100,-260,185),(2250,-170,175),(2300,160,145),60.),
        ("Ruins",300,450,(5000,700,420),(5650,380,250),(6400,0,100),40.)
    ]
    for name,start,end,first,last,look,lens in specs:
        target=unreal.Vector(*look)
        def rotation(p):return unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*p),target)
        camera=actors.spawn_actor_from_class(unreal.CineCameraActor,unreal.Vector(*first),rotation(first))
        if not camera:raise RuntimeError("camera creation failed")
        camera.set_actor_label("Genesis_"+name);camera.get_cine_camera_component().set_current_focal_length(lens)
        binding=sequence.add_possessable(camera)
        track=binding.add_track(unreal.MovieScene3DTransformTrack);section=track.add_section();section.set_range(start,end)
        channels=section.get_all_channels()
        if len(channels)<9:raise RuntimeError("expected transform channels")
        for frame,p in [(start,first),(end-1,last)]:
            rot=rotation(p)
            for channel,value in zip(channels,(*p,rot.roll,rot.pitch,rot.yaw,1.,1.,1.)):
                channel.add_key(unreal.FrameNumber(frame),float(value))
        cut=cuts.add_section();cut.set_range(start,end)
        cut.set_camera_binding_id(sequence.get_binding_id(binding))
    config=json.loads((ROOT/"Content/GenesisData/production.json").read_text())
    entry=config["assets"].get("guide",{})
    if entry.get("facial_animation"):
        anim=lib.load_asset(entry["facial_animation"])
        guide=next((a for a in actors.get_all_level_actors() if a.actor_has_tag("GenesisGuideVisual")),None)
        if not isinstance(anim,unreal.AnimSequenceBase) or not isinstance(guide,unreal.SkeletalMeshActor):
            raise RuntimeError("facial_animation requires a compatible authored skeletal guide and animation asset; MetaHuman facial tracks must be authored natively")
        bind=sequence.add_possessable(guide.skeletal_mesh_component)
        track=bind.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        section=track.add_section();section.set_range(150,300)
        params=section.get_editor_property("params");params.set_editor_property("animation",anim)
        section.set_editor_property("params",params)
    if not lib.save_loaded_asset(sequence,False) or not levels.save_current_level():raise RuntimeError("sequence or map save failed")
    unreal.log("Saved cinematic sequence. Run queue_render.py in the editor to enqueue PNG frames.")
if __name__=="__main__":run()
