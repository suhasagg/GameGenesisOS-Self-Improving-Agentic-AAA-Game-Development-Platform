from dataclasses import dataclass
from math import isfinite
from .face import CHANNELS, FaceFrame, validate_track

@dataclass(frozen=True)
class RenderBudget:
    target_fps: int=60
    gpu_ms: float=12.0
    max_triangles: int=200000
    max_texture_mib: int=256
    def __post_init__(self):
        if not 1<=self.target_fps<=120 or not isfinite(self.gpu_ms) or not 0<self.gpu_ms<=1000/self.target_fps or min(self.max_triangles,self.max_texture_mib)<=0:
            raise ValueError('invalid render budget')

def assess_rig(channels: list[str], triangle_count: int, texture_mib: float, budget=RenderBudget()):
    if triangle_count<0 or not isfinite(texture_mib) or texture_mib<0: raise ValueError('invalid asset metrics')
    missing=sorted(set(CHANNELS)-set(channels))
    failures=[]
    if missing: failures.append('missing facial curves: '+','.join(missing))
    if triangle_count>budget.max_triangles: failures.append('triangle budget exceeded')
    if texture_mib>budget.max_texture_mib: failures.append('texture budget exceeded')
    return {'accepted':not failures,'failures':failures,'coverage':1-len(missing)/len(CHANNELS),'gpu_verified':False}

def assess_track(frames: list[FaceFrame]):
    validate_track(frames)
    tracked=sum(f.tracked for f in frames)/len(frames)
    gaps=[b.time_ms-a.time_ms for a,b in zip(frames,frames[1:])]
    return {'tracked_ratio':tracked,'max_gap_ms':max(gaps,default=0),'accepted':tracked>=.9 and max(gaps,default=0)<=100}
