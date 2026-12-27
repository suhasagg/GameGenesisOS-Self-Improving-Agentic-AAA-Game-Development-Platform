"""Local consent-based face capture; no camera image is uploaded or retained."""
from pathlib import Path
import json, time, math
from .face import FaceFrame, FaceFilter, INDEX, validate_track

def capture_video(source: str, model: Path, output: Path, *, max_seconds: int=30, camera: bool=False, consent: bool=False):
    if not consent: raise PermissionError('explicit performer consent required')
    if not 1<=max_seconds<=600 or not model.is_file(): raise ValueError('valid model and duration (1-600s) required')
    import cv2
    import mediapipe as mp
    if not camera and not Path(source).is_file(): raise ValueError('local video file required')
    cap = cv2.VideoCapture(int(source) if camera else str(Path(source)))
    if not cap.isOpened(): cap.release(); raise RuntimeError('cannot open capture source')
    options = mp.tasks.vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(model)), running_mode=mp.tasks.vision.RunningMode.VIDEO, num_faces=1, output_face_blendshapes=True, min_face_detection_confidence=.6, min_face_presence_confidence=.6, min_tracking_confidence=.6)
    fps=cap.get(cv2.CAP_PROP_FPS); fps=fps if math.isfinite(fps) and fps>0 else 30.
    frames=[]; smoother=FaceFilter(); start=time.monotonic(); last=-1
    try:
        with mp.tasks.vision.FaceLandmarker.create_from_options(options) as tracker:
            while len(frames)<max_seconds*120:
                ok,bgr=cap.read()
                if not ok: break
                ts=max(last+1, int((time.monotonic()-start)*1000) if camera else round(len(frames)*1000/fps))
                if ts>=max_seconds*1000: break
                last=ts
                result=tracker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)),ts)
                detected=bool(result.face_blendshapes)
                weights={c.category_name:c.score for c in result.face_blendshapes[0] if c.category_name in INDEX} if detected else {}
                frames.append(smoother.apply(FaceFrame(ts,weights,detected)))
    finally: cap.release()
    validate_track(frames)
    if not any(f.tracked for f in frames): raise RuntimeError('no face tracked')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps({'schema':'genesis.face.v1','source':'consented-performance','frames':[f.json() for f in frames]},separators=(',',':')))
    return len(frames)
