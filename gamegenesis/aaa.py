"""Local, deterministic UE5 production compiler and evidence-based release gates.

A catalog is an explicit authorization boundary, not a search over private media.
No paid calls, SDK download, or implicit external asset fetching.
"""
from __future__ import annotations
import csv, hashlib, json, math, re, shutil, struct
from pathlib import Path
from .face import CHANNELS
from .gamebuild import assess_layout

TEMPLATE = Path(__file__).parent / "runtime" / "ue5"
STATIC = ("ground", "road", "crate", "barrel", "pillar", "lamp", "tree", "ruin", "rock", "drone", "relic")
ACTORS = ("hero", "guide")
PROFILES = {
    "quality30": {"fps": 30, "gpu_ms": 29., "cpu_ms": 29., "vram_mib": 8192, "screen_percentage": 100, "quality": 3, "shadow": 3},
    "performance60": {"fps": 60, "gpu_ms": 14., "cpu_ms": 14., "vram_mib": 6144, "screen_percentage": 77, "quality": 2, "shadow": 2},
    "cinematic": {"fps": 30, "gpu_ms": 32., "cpu_ms": 32., "vram_mib": 12288, "screen_percentage": 100, "quality": 4, "shadow": 4},
}
OBJECT_PATH = re.compile(r"/Game/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)?\Z")

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def read_json(path: Path, limit=8*1024*1024):
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("missing or oversized JSON: " + str(path))
    return json.loads(path.read_text(encoding="utf-8"))

def inspect_asset(path: Path) -> dict:
    """Metadata audit of a self-contained GLB, not a visual or deformation assessment."""
    if path.suffix.lower() != ".glb" or not path.is_file() or not 20 <= path.stat().st_size <= 250*1024*1024:
        raise ValueError("expected self-contained GLB <=250 MiB")
    with path.open("rb") as f:
        magic, version, total, n, kind = struct.unpack("<4sIIII", f.read(20))
        if magic != b"glTF" or version != 2 or total != path.stat().st_size or kind != 0x4e4f534a or not 0<n<=min(16*1024*1024, total-20):
            raise ValueError("invalid GLB header")
        doc = json.loads(f.read(n))
        bin_header = f.read(8)
        if len(bin_header) != 8: raise ValueError("missing GLB binary chunk")
        bin_size, bin_kind = struct.unpack("<II", bin_header)
        if bin_kind != 0x004e4942 or 28+n+bin_size != total: raise ValueError("invalid binary chunk")
    if doc.get("asset", {}).get("version") != "2.0":
        raise ValueError("not glTF 2")
    buffers = doc.get("buffers", [])
    if len(buffers)!=1 or buffers[0].get("uri") or not 0<buffers[0].get("byteLength",0)<=bin_size:
        raise ValueError("external or invalid buffer")
    views=doc.get("bufferViews", [])
    for v in views:
        if v.get("buffer")!=0 or not 0<=v.get("byteOffset",0) or not 0<v.get("byteLength",0) or v.get("byteOffset",0)+v["byteLength"]>buffers[0]["byteLength"]:
            raise ValueError("invalid buffer view")
    for im in doc.get("images",[]):
        if im.get("uri") or type(im.get("bufferView")) is not int or not 0<=im["bufferView"]<len(views):
            raise ValueError("images must be embedded")
    access = doc.get("accessors", [])
    def count(index):
        if type(index) is not int or not 0<=index<len(access):raise ValueError("invalid accessor")
        value=access[index].get("count")
        if type(value) is not int or not 0<value<=100_000_000:raise ValueError("invalid accessor count")
        return value
    tris = 0; morphs=set(); skinned=0; primitive_count=0
    for mesh in doc.get("meshes", []):
        names=mesh.get("extras",{}).get("targetNames",[])
        for p in mesh.get("primitives", []):
            if p.get("mode",4)!=4:raise ValueError("only triangle-list meshes supported")
            attr=p.get("attributes",{})
            vertices=count(attr.get("POSITION"))
            indices=count(p["indices"]) if "indices" in p else vertices
            if indices%3:raise ValueError("invalid triangle index count")
            tris+=indices//3;primitive_count+=1
            if "JOINTS_0" in attr and "WEIGHTS_0" in attr:
                if count(attr["JOINTS_0"])!=vertices or count(attr["WEIGHTS_0"])!=vertices:raise ValueError("invalid skin accessor count")
                skinned+=1
            targets=p.get("targets",[])
            if len(names)==len(targets):morphs.update(x for x in names if isinstance(x,str))
    if not tris or tris>20_000_000:raise ValueError("triangle limits")
    textures=doc.get("textures",[])
    def has_texture(slot):
        return isinstance(slot,dict) and type(slot.get("index")) is int and 0<=slot["index"]<len(textures)
    materials=doc.get("materials",[])
    pbr=sum(has_texture(m.get("pbrMetallicRoughness",{}).get("baseColorTexture")) and has_texture(m.get("normalTexture")) and has_texture(m.get("pbrMetallicRoughness",{}).get("metallicRoughnessTexture")) for m in materials)
    return {"triangles":tris,"primitive_count":primitive_count,"embedded_images":len(doc.get("images",[])),
            "pbr_materials":pbr,"materials":len(materials),"skinned_primitives":skinned,
            "skins":len(doc.get("skins",[])),"animations":len(doc.get("animations",[])),
            "morphs":sorted(morphs),"canonical_coverage":len(set(CHANNELS)&morphs)/len(CHANNELS),
            "bytes":total,"sha256":digest(path),"visual_quality_verified":False}

def review_catalog(catalog: Path | None, required: set[str], strict=False):
    base=catalog.resolve().parent if catalog else None
    data=read_json(catalog) if catalog else {"schema":"genesis.aaa.catalog.v1","assets":[]}
    if data.get("schema")!="genesis.aaa.catalog.v1" or not isinstance(data.get("assets"),list) or len(data["assets"])>30:
        raise ValueError("invalid catalog")
    entries={}; checks=[]
    for entry in data["assets"]:
        role=entry.get("role")
        if role not in (*STATIC,*ACTORS) or role in entries:raise ValueError("unknown or duplicate role")
        if entry.get("approved") is not True or not isinstance(entry.get("license"),str) or not 1<=len(entry["license"].strip())<=500:
            raise PermissionError("asset authorization and license required: "+role)
        item={k:entry[k] for k in ("role","license","approved")}
        if entry.get("kind")=="glb":
            rel=Path(entry.get("path",""))
            if rel.is_absolute() or ".." in rel.parts:raise ValueError("GLB must be relative to catalog")
            path=(base/rel).resolve()
            if not path.is_relative_to(base):raise ValueError("asset escapes catalog directory")
            metrics=inspect_asset(path)
            if entry.get("sha256")!=metrics["sha256"]:raise ValueError("asset checksum mismatch: "+role)
            candidate=metrics["pbr_materials"]>0 and (role not in ACTORS or (metrics["skins"]>0 and metrics["skinned_primitives"]>0 and metrics["canonical_coverage"]==1))
            if role in STATIC and metrics["skins"]:raise ValueError("static role must not be skinned")
            item.update(kind="glb",source=str(path),metrics=metrics,structural_candidate=candidate,
                        rig="canonical" if role in ACTORS else "static")
        elif entry.get("kind")=="native":
            asset=entry.get("asset","")
            if not OBJECT_PATH.fullmatch(asset):raise ValueError("invalid native asset path")
            rig=entry.get("rig","static")
            if rig not in (("canonical","metahuman","custom") if role in ACTORS else ("static",)):raise ValueError("invalid rig type")
            item.update(kind="native",asset=asset,rig=rig,structural_candidate=None)
            for key in ("animation","anim_class"):
                if key in entry:
                    if role not in ACTORS or not OBJECT_PATH.fullmatch(entry[key]):raise ValueError("invalid animation asset path")
                    item[key]=entry[key]
            if entry.get("facial_animation"):
                if role!="guide" or not OBJECT_PATH.fullmatch(entry["facial_animation"]):raise ValueError("invalid facial animation asset")
                item["facial_animation"]=entry["facial_animation"]
        else:raise ValueError("catalog kind must be glb or native")
        entries[role]=item
        checks.append({"role":role,"status":"requires_engine_asset_inspection" if item["kind"]=="native" else ("structural_candidate" if item["structural_candidate"] else "preview_only")})
    missing=sorted(required-entries.keys())
    rejected=sorted(r for r in required&entries.keys() if entries[r]["structural_candidate"] is False)
    if strict and (missing or rejected):raise ValueError("strict asset gate: missing="+str(missing)+" preview_only="+str(rejected))
    return entries,{"missing":missing,"preview_only":rejected,"checks":checks,"strict":strict,"human_visual_review_required":True}

def profile_ini(name):
    p=PROFILES[name]
    return f"""[/Script/Engine.RendererSettings]
r.DynamicGlobalIlluminationMethod=1
r.ReflectionMethod=1
r.GenerateMeshDistanceFields=True
r.Shadow.Virtual.Enable=1
r.Nanite.ProjectEnabled=True
r.AntiAliasingMethod=4
r.AllowStaticLighting=False

[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX12
+D3D12TargetedShaderFormats=PCD3D_SM6

[/Script/EngineSettings.GameMapsSettings]
GameDefaultMap=/Game/Genesis/RelicSignal
EditorStartupMap=/Game/Genesis/RelicSignal
GlobalDefaultGameMode=/Script/GenesisAAA.GenesisGameMode

[SystemSettings]
r.ScreenPercentage={p['screen_percentage']}
sg.GlobalIlluminationQuality={p['quality']}
sg.ReflectionQuality={p['quality']}
sg.ShadowQuality={p['shadow']}
t.MaxFPS={p['fps']}
"""

def graphics_plan(profile: str, game: dict) -> dict:
    if profile not in PROFILES:raise ValueError("unknown graphics profile")
    required={"ground","road","hero","guide","drone","relic"}|{x["kind"] for x in game["props"]}
    if not required<=set(STATIC+ACTORS):raise ValueError("unknown prop roles")
    return {"schema":"genesis.aaa.plan.v1","profile":profile,"budgets":PROFILES[profile],
            "required_roles":sorted(required),"pipeline":["layout_agent","asset_provenance_agent","geometry_and_rig_audit",
            "render_profile_agent","editor_import_and_level_builder","sequencer_director","telemetry_evaluator"],
            "engine_verified":False,"requires_licensed_character_assets":True,"ps5_certified":False}

def compile_aaa(game: Path, dest: Path, *, catalog: Path|None=None, profile="performance60", strict=False, face_plugin:Path|None=None):
    if profile not in PROFILES:raise ValueError("unknown graphics profile")
    data=read_json(game,2*1024*1024)
    if data.get("schema")!="genesis.playable.v1" or not assess_layout(data)["passed"]:raise ValueError("invalid or unreachable playable manifest")
    plan=graphics_plan(profile,data)
    required=set(plan["required_roles"])
    entries,gate=review_catalog(catalog,required,strict)
    # Source geometry limits are pre-import hints, not VRAM or actual GPU estimates.
    cap=250_000 if profile=="performance60" else 500_000
    over=[]
    for role,e in entries.items():
        if e["kind"]=="glb" and e["metrics"]["triangles"]>(cap if role in ACTORS else cap*4):
            over.append(role)
    gate["source_triangle_budget_exceeded"]=sorted(over)
    if strict and over:raise ValueError("source triangle budget exceeded: "+str(over))
    dest=dest.resolve()
    if dest.exists():raise FileExistsError("fresh project destination required")
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Stage all data in a new sibling and publish only a complete project.
    import tempfile
    with tempfile.TemporaryDirectory(prefix=".genesis-aaa-",dir=dest.parent) as tmp:
        root=Path(tmp)/"project";shutil.copytree(TEMPLATE,root,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        (root/"Config"/"DefaultEngine.ini").write_text(profile_ini(profile))
        bundle=root/"Content"/"GenesisData";bundle.mkdir()
        for role,entry in sorted(entries.items()):
            if entry["kind"]=="glb":
                source=Path(entry.pop("source"));file=root/"AssetSources"/(role+".glb");file.parent.mkdir(exist_ok=True)
                shutil.copyfile(source,file)
                if digest(file)!=entry["metrics"]["sha256"]:raise ValueError("asset changed during staging")
                entry["file"]="AssetSources/"+role+".glb"
        package={"schema":"genesis.aaa.project.v1","game":data,"assets":entries,"profile":profile,
                 "budgets":PROFILES[profile],"gate":gate,"plan":plan,
                 "stages":["layout_verified","catalog_audited","sources_staged","editor_import_pending","hardware_evidence_pending"],
                 "engine_verified":False,"photorealism_verified":False,"ps5_certified":False}
        (bundle/"production.json").write_text(json.dumps(package,indent=2),encoding="utf-8")
        if face_plugin:
            if not (face_plugin/"GenesisFace.uplugin").is_file():raise ValueError("invalid face plugin")
            shutil.copytree(face_plugin,root/"Plugins"/"GenesisFace")
            uproject=root/"GenesisAAA.uproject"; desc=json.loads(uproject.read_text())
            desc["Plugins"].append({"Name":"GenesisFace","Enabled":True})
            uproject.write_text(json.dumps(desc,indent=2))
        root.rename(dest)
    return package

def assess_performance(csv_path:Path, profile:str, *, hardware:str, build:str):
    """Evaluate measured frame evidence; never claim platform certification."""
    if profile not in PROFILES or not hardware.strip() or not build.strip():raise ValueError("profile, hardware, build required")
    if not csv_path.is_file() or csv_path.stat().st_size>32*1024*1024:raise ValueError("invalid telemetry file")
    fields=("frame_ms","gpu_ms","game_ms","render_ms","vram_mib");values={k:[] for k in fields}
    with csv_path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or not set(fields)<=set(reader.fieldnames):raise ValueError("required telemetry columns missing")
        for row in reader:
            if len(values["frame_ms"])>=200_000:raise ValueError("too many samples")
            for k in fields:
                try:val=float(row[k])
                except (TypeError,ValueError):raise ValueError("invalid telemetry value") from None
                if not math.isfinite(val) or val<=0:raise ValueError("invalid telemetry value")
                values[k].append(val)
    n=len(values["frame_ms"])
    if n<300:raise ValueError("at least 300 measured frames required")
    def percentile(k,q):
        a=sorted(values[k]);return round(a[math.ceil(q*n)-1],4)
    p=PROFILES[profile];stats={k:{"p95":percentile(k,.95),"p99":percentile(k,.99),"max":max(values[k])} for k in fields}
    checks={"frame_p95":stats["frame_ms"]["p95"]<=1000/p["fps"],"frame_p99":stats["frame_ms"]["p99"]<=1.25*1000/p["fps"],
            "gpu":stats["gpu_ms"]["p95"]<=p["gpu_ms"],"game":stats["game_ms"]["p95"]<=p["cpu_ms"],
            "render":stats["render_ms"]["p95"]<=p["cpu_ms"],"vram":stats["vram_mib"]["max"]<=p["vram_mib"]}
    suggestions=[]
    if not checks["gpu"]:suggestions.append("reduce internal resolution / Lumen and shadow scalability; remeasure")
    if not checks["game"]:suggestions.append("profile gameplay and skeletal animation update rates; remeasure")
    if not checks["render"]:suggestions.append("profile draw calls and streaming / instancing; remeasure")
    if not checks["vram"]:suggestions.append("audit texture streaming, skeletal LODs and resident resources; remeasure")
    if not checks["frame_p99"]:suggestions.append("inspect shader compilation, streaming and hitch traces")
    return {"schema":"genesis.aaa.performance.v1","profile":profile,"hardware":hardware,"build":build,
            "samples":n,"stats":stats,"checks":checks,"passed":all(checks.values()),"suggestions":suggestions,
            "evidence_sha256":digest(csv_path),"source":"operator-supplied measured CSV; provenance not independently verified","ps5_certified":False}
