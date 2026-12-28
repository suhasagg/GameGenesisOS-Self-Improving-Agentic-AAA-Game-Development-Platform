import json, tempfile, unittest, struct
from pathlib import Path
from gamegenesis.aaa import compile_aaa, inspect_asset, review_catalog, digest, assess_performance, PROFILES
from gamegenesis.agents import Brief
from gamegenesis.gamebuild import compile_game
from gamegenesis.face import CHANNELS

def fixture_glb(path,*,skin=False,complete=False,external=False):
    # Bounded synthetic GLB metadata fixture (not an import-ready visual asset).
    attrs={"POSITION":0};access=[{"count":3}];targets=[]
    if skin:
        attrs.update(JOINTS_0=0,WEIGHTS_0=0)
        targets=[{"POSITION":0} for _ in (CHANNELS if complete else ["jawOpen"])]
    doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":4}],"bufferViews":[{"buffer":0,"byteLength":4}],
         "accessors":access,"meshes":[{"primitives":[{"attributes":attrs,"targets":targets}],
                                      "extras":{"targetNames":list(CHANNELS) if complete else ["jawOpen"]}}],
         "images":[{"bufferView":0,"mimeType":"image/png"}],
         "textures":[{"source":0}],"materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicRoughnessTexture":{"index":0}},
                                               "normalTexture":{"index":0}}]}
    if skin:doc["skins"]=[{"joints":[0]}]
    if external:doc["images"][0]["uri"]="https://example.invalid/texture.png"
    js=json.dumps(doc).encode();js+=b" "*(-len(js)%4);blob=b"1234"
    path.write_bytes(struct.pack("<4sIIII",b"glTF",2,28+len(js)+len(blob),len(js),0x4e4f534a)+js+struct.pack("<II",len(blob),0x004e4942)+blob)

class AAA(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name)
        self.game=self.root/"game.json";self.game.write_text(json.dumps(compile_game(Brief("Relic Signal","adventure","Discover ruins"))[0]))
    def tearDown(self):self.t.cleanup()
    def catalog(self,items):
        p=self.root/"catalog.json";p.write_text(json.dumps({"schema":"genesis.aaa.catalog.v1","assets":items}));return p
    def entry(self,role="ground",**kwargs):
        p=self.root/(role+".glb");fixture_glb(p,**kwargs)
        return {"role":role,"kind":"glb","path":p.name,"sha256":digest(p),"approved":True,"license":"original fixture"}
    def test_actual_project_generated_no_overwrite(self):
        target=self.root/"project";catalog=self.catalog([self.entry()])
        r=compile_aaa(self.game,target,catalog=catalog)
        self.assertTrue((target/"GenesisAAA.uproject").exists())
        self.assertTrue((target/"Content/Python/build_level.py").exists())
        self.assertTrue((target/"Source/GenesisAAA/GenesisGameMode.cpp").exists())
        self.assertEqual(digest(target/"AssetSources/ground.glb"),digest(self.root/"ground.glb"))
        self.assertFalse(r["engine_verified"]);self.assertFalse(r["ps5_certified"])
        self.assertIn("hero",r["gate"]["missing"])
        self.assertIn("r.DynamicGlobalIlluminationMethod=1",(target/"Config/DefaultEngine.ini").read_text())
        with self.assertRaises(FileExistsError):compile_aaa(self.game,target)
    def test_strict_missing_rejects_without_project(self):
        target=self.root/"project"
        with self.assertRaises(ValueError):compile_aaa(self.game,target,strict=True)
        self.assertFalse(target.exists())
    def test_partial_face_rejected(self):
        item=self.entry("hero",skin=True)
        _,gate=review_catalog(self.catalog([item]),{"hero"})
        self.assertEqual(gate["preview_only"],["hero"])
        with self.assertRaises(ValueError):review_catalog(self.catalog([item]),{"hero"},strict=True)
    def test_full_curve_metadata_candidate_not_visual_proof(self):
        item=self.entry("hero",skin=True,complete=True)
        assets,gate=review_catalog(self.catalog([item]),{"hero"},strict=True)
        self.assertEqual(assets["hero"]["metrics"]["canonical_coverage"],1)
        self.assertFalse(assets["hero"]["metrics"]["visual_quality_verified"])
    def test_unauthorized_and_tampered(self):
        item=self.entry()
        for change,exc in [({"approved":False},PermissionError),({"sha256":"a"*64},ValueError),({"path":"../outside.glb"},ValueError)]:
            with self.assertRaises(exc):review_catalog(self.catalog([{**item,**change}]),{"ground"})
    def test_external_glb_rejected(self):
        p=self.root/"external.glb";fixture_glb(p,external=True)
        with self.assertRaises(ValueError):inspect_asset(p)
    def test_native_metadata_pending(self):
        p=self.catalog([{"role":"guide","kind":"native","asset":"/Game/Characters/BP_Iona.BP_Iona","rig":"metahuman","approved":True,"license":"operator attested"}])
        a,g=review_catalog(p,{"guide"},strict=True)
        self.assertIsNone(a["guide"]["structural_candidate"])
        self.assertEqual(g["checks"][0]["status"],"requires_engine_asset_inspection")
    def test_profiles_and_measured_gate(self):
        p=self.root/"frame.csv"
        def evaluate(rows):
            p.write_text("frame_ms,gpu_ms,game_ms,render_ms,vram_mib\n"+rows)
            return assess_performance(p,"performance60",hardware="test fixture",build="test fixture")
        self.assertTrue(evaluate("15,12,8,9,5000\n"*300)["passed"])
        r=evaluate("29,25,8,10,7000\n"*300)
        self.assertFalse(r["passed"]);self.assertFalse(r["ps5_certified"]);self.assertTrue(r["suggestions"])
        with self.assertRaises(ValueError):evaluate("15,12,8,9,5000\n"*299)
        with self.assertRaises(ValueError):evaluate("nan,12,8,9,5000\n"*300)
    def test_cinematic_and_quality_profile(self):
        for p in PROFILES:
            target=self.root/p
            compile_aaa(self.game,target,profile=p)
            self.assertIn("MovieRenderPipeline",(target/"GenesisAAA.uproject").read_text())
            self.assertIn(f"t.MaxFPS={PROFILES[p]['fps']}",(target/"Config/DefaultEngine.ini").read_text())
