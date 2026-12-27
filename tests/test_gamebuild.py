import json, tempfile, shutil, struct, unittest
from pathlib import Path
from gamegenesis.agents import Brief
from gamegenesis.gamebuild import compile_game, assess_layout, build_game, engine_playtest, inspect_glb, pack_game, select_theme, improve_game

class BuildTests(unittest.TestCase):
    def setUp(self):self.brief=Brief('Relic Signal','adventure','Follow a signal through an outpost into ruins.')
    def test_deterministic_and_seed_variation(self):
        a,r=compile_game(self.brief,seed=42);b,_=compile_game(self.brief,seed=42);c,_=compile_game(self.brief,seed=43)
        self.assertEqual(a,b);self.assertNotEqual(a['props'],c['props']);self.assertTrue(r['layout_validation']['passed']);self.assertEqual(a['schema'],'genesis.playable.v1')
    def test_variants_and_difficulty(self):
        for theme in ('forest','industrial','coastal','desert','snow'):
            config,_=compile_game(self.brief,theme=theme,difficulty='challenge');self.assertEqual(config['theme'],theme);self.assertEqual(len(config['enemies']),3);self.assertTrue(assess_layout(config)['passed'])
        self.assertEqual(select_theme(Brief('Ice','adventure','Cross the snow'),'auto'),'snow')
    def test_collision_audit(self):
        c,_=compile_game(self.brief);c['props'].append({'x':0,'z':1,'width':3,'depth':3,'collider':True});self.assertFalse(assess_layout(c)['passed'])
    def test_invalid_parameters(self):
        for options in ({'seed':-1},{'difficulty':'bad'},{'theme':'bad'}):
            with self.assertRaises(ValueError):compile_game(self.brief,**options)
    def test_build_folder_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/'game';r=build_game(self.brief,project);self.assertTrue((project/'project.godot').is_file());self.assertTrue((project/'scripts/main.gd').is_file());self.assertTrue(r['layout_validation']['passed'])
            with self.assertRaises(FileExistsError):build_game(self.brief,project)
    def test_glb_validation_external_resource(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.glb';data=json.dumps({'asset':{'version':'2.0'},'buffers':[{'uri':'https://example.invalid/file.bin'}]}).encode();p.write_bytes(struct.pack('<4sIIII',b'glTF',2,len(data)+20,len(data),0x4e4f534a)+data)
            with self.assertRaises(ValueError):inspect_glb(p)
    def test_track_consent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'face.json';p.write_text(json.dumps({'schema':'genesis.face.v1','source':'consented-performance','frames':[{'time_ms':0,'weights':{'jawOpen':.2},'tracked':True}]}))
            with self.assertRaises(PermissionError):build_game(self.brief,Path(d)/'game',face_track=p)
            r=build_game(self.brief,Path(d)/'game',face_track=p,face_consent=True);self.assertEqual(r['face_track']['source'],'consented-performance')
    @unittest.skipUnless(shutil.which('godot'),'Godot engine not installed')
    def test_real_engine_and_package(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/'game';build_game(self.brief,project,seed=8,difficulty='story',theme='snow');result=engine_playtest(project);self.assertTrue(result['passed'],result);self.assertTrue(result['checks']['physical_gate_locked_and_unlocked']);self.assertTrue(result['checks']['save_roundtrip'])
            p=pack_game(project,Path(d)/'game.pck');self.assertGreater(p.stat().st_size,1000)
    @unittest.skipUnless(shutil.which('godot'),'Godot engine not installed')
    def test_challenge_engine_improvement(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/'game';build_game(self.brief,project,seed=102,difficulty='challenge',theme='coastal');report=improve_game(project);self.assertTrue(report['passed'],report);self.assertLessEqual(len(report['history']),3)
    @unittest.skipUnless(shutil.which('godot'),'Godot engine not installed')
    def test_failure_then_bounded_repair(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/'game';build_game(self.brief,project,seed=21,difficulty='challenge');p=project/'game.json';c=json.loads(p.read_text())
            for enemy in c['enemies']:enemy['damage']=65;enemy['hp']=100
            p.write_text(json.dumps(c));r=improve_game(project)
            self.assertFalse(r['history'][0]['result']['passed']);self.assertTrue(r['passed'],r);self.assertLessEqual(len(r['history']),3)
