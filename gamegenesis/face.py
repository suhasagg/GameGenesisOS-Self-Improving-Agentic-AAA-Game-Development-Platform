"""Provider-independent facial curves, calibration, retarget and performance tracks."""
from __future__ import annotations
from dataclasses import dataclass
from math import exp, isfinite
from typing import Mapping, Iterable

# ARKit-style names; _neutral emitted by some trackers is deliberately excluded.
CHANNELS = tuple('browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight cheekPuff cheekSquintLeft cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight jawForward jawLeft jawOpen jawRight mouthClose mouthDimpleLeft mouthDimpleRight mouthFrownLeft mouthFrownRight mouthFunnel mouthLeft mouthLowerDownLeft mouthLowerDownRight mouthPressLeft mouthPressRight mouthPucker mouthRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper mouthSmileLeft mouthSmileRight mouthStretchLeft mouthStretchRight mouthUpperUpLeft mouthUpperUpRight noseSneerLeft noseSneerRight tongueOut'.split())
INDEX = frozenset(CHANNELS)

def unit(x: float) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x):
        raise ValueError('curve must be a finite numeric value')
    return min(1.0, max(0.0, float(x)))

def curves(values: Mapping[str, float], *, strict: bool = False) -> dict[str, float]:
    if strict and set(values) - INDEX:
        raise ValueError('unknown facial channel')
    return {k: unit(values.get(k, 0.0)) for k in CHANNELS}

@dataclass(frozen=True)
class FaceFrame:
    time_ms: int
    weights: Mapping[str, float]
    tracked: bool = True
    def __post_init__(self):
        if type(self.time_ms) is not int or self.time_ms < 0:
            raise ValueError('time_ms must be a nonnegative integer')
        if not isinstance(self.tracked, bool):
            raise ValueError('tracked must be boolean')
        object.__setattr__(self, 'weights', curves(self.weights, strict=True))
    def json(self):
        return {'time_ms': self.time_ms, 'weights': dict(self.weights), 'tracked': self.tracked}

class FaceFilter:
    """Time-based EMA; a missing face fades toward neutral instead of freezing."""
    def __init__(self, tau_ms: float = 60, loss_tau_ms: float = 180, neutral: Mapping[str,float] | None = None):
        if not (isfinite(tau_ms) and isfinite(loss_tau_ms) and min(tau_ms,loss_tau_ms)>0):
            raise ValueError('time constants must be positive and finite')
        self.tau, self.loss_tau = tau_ms, loss_tau_ms
        self.neutral = curves(neutral or {})
        self.previous: FaceFrame | None = None
    def apply(self, frame: FaceFrame) -> FaceFrame:
        prev = self.previous
        if prev and frame.time_ms <= prev.time_ms:
            raise ValueError('non-monotonic face sample')
        target = {k: max(0.,(frame.weights[k]-self.neutral[k])/max(.01,1-self.neutral[k])) if frame.tracked else 0. for k in CHANNELS}
        alpha = 1. if prev is None else 1-exp(-(frame.time_ms-prev.time_ms)/(self.tau if frame.tracked else self.loss_tau))
        # Preserve fast blink onset while smoothing noisy expression channels.
        result = {k: (target[k] if prev is None else prev.weights[k] + (1. if frame.tracked and k.startswith('eyeBlink') and target[k]>prev.weights[k] else alpha)*(target[k]-prev.weights[k])) for k in CHANNELS}
        self.previous = FaceFrame(frame.time_ms, result, frame.tracked)
        return self.previous

def calibrate(samples: Iterable[FaceFrame]) -> dict[str,float]:
    samples = [s for s in samples if s.tracked]
    if not samples:
        raise ValueError('calibration needs tracked neutral frames')
    return {k: sorted(s.weights[k] for s in samples)[len(samples)//2] for k in CHANNELS}

PRESETS = {
    'neutral': {}, 'joy': {'mouthSmileLeft':.9,'mouthSmileRight':.9,'cheekSquintLeft':.52,'cheekSquintRight':.52},
    'anger': {'browDownLeft':.8,'browDownRight':.8,'eyeSquintLeft':.65,'eyeSquintRight':.65,'mouthPressLeft':.55,'mouthPressRight':.55,'noseSneerLeft':.4},
    'sadness': {'browInnerUp':.8,'mouthFrownLeft':.7,'mouthFrownRight':.7,'eyeLookDownLeft':.2,'eyeLookDownRight':.2},
    'surprise': {'browInnerUp':.8,'browOuterUpLeft':.75,'browOuterUpRight':.75,'eyeWideLeft':.85,'eyeWideRight':.85,'jawOpen':.65},
    'fear': {'browInnerUp':.75,'eyeWideLeft':.8,'eyeWideRight':.8,'mouthStretchLeft':.65,'mouthStretchRight':.65,'jawOpen':.3},
    'disgust': {'noseSneerLeft':.8,'noseSneerRight':.8,'mouthUpperUpLeft':.6,'mouthUpperUpRight':.6,'browDownLeft':.4},
}
# Timed phoneme inputs are supplied by a speech aligner; this is mapping, not ASR.
VISEMES = {'AA':{'jawOpen':.8},'EH':{'jawOpen':.45,'mouthStretchLeft':.3,'mouthStretchRight':.3},'IY':{'mouthStretchLeft':.65,'mouthStretchRight':.65,'jawOpen':.18},'OW':{'mouthFunnel':.66,'jawOpen':.35},'UW':{'mouthPucker':.85,'jawOpen':.15},'M':{'mouthClose':.95},'B':{'mouthClose':.95},'P':{'mouthClose':.95},'F':{'mouthRollLower':.65},'V':{'mouthRollLower':.65},'S':{'mouthStretchLeft':.4,'mouthStretchRight':.4},'SIL':{}}

def performance(time_ms: int, emotion: str = 'neutral', intensity: float = 1., phoneme: str = 'SIL', capture: FaceFrame|None = None, capture_mix: float=1.) -> FaceFrame:
    if emotion not in PRESETS or phoneme not in VISEMES:
        raise ValueError('unsupported emotion or phoneme')
    strength, mix = unit(intensity), unit(capture_mix)
    expression = {k:v*strength for k,v in PRESETS[emotion].items()}
    if capture and capture.tracked:
        if abs(capture.time_ms-time_ms)>100:
            raise ValueError('capture sample not aligned to render time')
        expression = {k:(1-mix)*expression.get(k,0)+mix*capture.weights[k] for k in CHANNELS}
    else:
        for k,v in VISEMES[phoneme].items(): expression[k] = max(expression.get(k,0),v)
        if phoneme in ('M','B','P'): expression['jawOpen']=0.02
    return FaceFrame(time_ms,expression,capture.tracked if capture else False)

def retarget(frame: FaceFrame, mapping: Mapping[str,str], *, gain: Mapping[str,float]|None=None) -> dict[str,float]:
    if set(mapping)-INDEX or len(set(mapping.values()))!=len(mapping):
        raise ValueError('invalid or ambiguous rig mapping')
    gains=gain or {}
    return {target:unit(frame.weights[source]*gains.get(source,1.)) for source,target in mapping.items()}

def validate_track(frames: Iterable[FaceFrame]) -> list[FaceFrame]:
    result=list(frames)
    if not result or any(b.time_ms<=a.time_ms for a,b in zip(result,result[1:])):
        raise ValueError('track empty or non-monotonic')
    return result
