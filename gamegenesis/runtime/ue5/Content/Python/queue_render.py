"""Explicit Movie Render Queue job; does not delete existing jobs or start without approval."""
import os
from pathlib import Path
import unreal

def enqueue():
    root=Path(unreal.Paths.project_dir()).resolve()
    dest=root/"Saved"/"GenesisCinematic"
    if dest.exists():raise FileExistsError("use fresh cinematic output directory")
    subsystem=unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    if subsystem.is_rendering():raise RuntimeError("renderer busy")
    queue=subsystem.get_queue()
    # Avoid accidentally launching existing user jobs.
    if queue.get_jobs():raise RuntimeError("use an empty Movie Render Queue")
    for path in ("/Game/Genesis/RelicSignal","/Game/Genesis/RelicSignalCinematic"):
        if not unreal.EditorAssetLibrary.does_asset_exist(path):raise RuntimeError("missing asset: "+path)
    job=queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.job_name="Relic Signal original cinematic"
    job.map=unreal.SoftObjectPath("/Game/Genesis/RelicSignal.RelicSignal")
    job.sequence=unreal.SoftObjectPath("/Game/Genesis/RelicSignalCinematic.RelicSignalCinematic")
    cfg=job.get_configuration()
    output=cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    output.output_directory=unreal.DirectoryPath(str(dest));output.output_resolution=unreal.IntPoint(1920,1080)
    output.file_name_format="{shot_name}/{frame_number}"
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa=cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting);aa.temporal_sample_count=8;aa.spatial_sample_count=1
    if os.environ.get("GENESIS_RENDER_APPROVED")=="1":
        subsystem.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
    else:unreal.log("Queued cinematic only; set GENESIS_RENDER_APPROVED=1 before running on an empty queue to render, or press Render (Local).")
if __name__=="__main__":enqueue()
