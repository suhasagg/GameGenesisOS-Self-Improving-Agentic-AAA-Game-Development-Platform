import json, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock
from gamegenesis.face import *
from gamegenesis.agents import Brief,run,playtest_agent,improvement_agent
from gamegenesis.store import Store
from gamegenesis.quality import assess_rig,assess_track
from gamegenesis.runway import Runway
from gamegenesis.llm import CreativeDirector
from gamegenesis.capture import capture_video

class FaceTests(unittest.TestCase):
    def test_contract(self): self.assertEqual(len(CHANNELS),52); self.assertEqual(len(INDEX),52)
    def test_bad_values(self):
        for weight in (float('nan'),float('inf'),True,'1'):
            with self.assertRaises(ValueError): FaceFrame(1,{'jawOpen':weight})
        with self.assertRaises(ValueError): FaceFrame(1,{'weird':.1})
    def test_clamp(self): self.assertEqual(FaceFrame(0,{'jawOpen':2}).weights['jawOpen'],1)
    def test_asymmetric(self):
        f=FaceFrame(15,{'mouthSmileLeft':.8}); self.assertEqual(f.weights['mouthSmileRight'],0);self.assertEqual(retarget(f,{'mouthSmileLeft':'Smile_L'}),{'Smile_L':.8})
    def test_ambiguous_mapping(self):
        with self.assertRaises(ValueError): retarget(FaceFrame(0,{}),{'mouthSmileLeft':'Smile','mouthSmileRight':'Smile'})
    def test_smoothing_and_loss(self):
        f=FaceFilter(); f.apply(FaceFrame(0,{})); motion=f.apply(FaceFrame(60,{'jawOpen':1,'eyeBlinkLeft':1}));self.assertAlmostEqual(motion.weights['jawOpen'],.63212,places=4);self.assertEqual(motion.weights['eyeBlinkLeft'],1); lost=f.apply(FaceFrame(240,{},False));self.assertLess(lost.weights['jawOpen'],motion.weights['jawOpen'])
    def test_time_order(self):
        f=FaceFilter(); f.apply(FaceFrame(10,{}));
        with self.assertRaises(ValueError): f.apply(FaceFrame(10,{}))
    def test_calibration(self):
        n=calibrate([FaceFrame(0,{'jawOpen':.1}),FaceFrame(1,{'jawOpen':.2}),FaceFrame(2,{'jawOpen':.3})]); self.assertEqual(n['jawOpen'],.2);self.assertAlmostEqual(FaceFilter(neutral=n).apply(FaceFrame(10,{'jawOpen':.6})).weights['jawOpen'],.5)
    def test_viseme(self): self.assertLess(performance(1,'surprise',1,'M').weights['jawOpen'],.03)
    def test_capture_priority(self): self.assertEqual(performance(100,'joy',1,'M',FaceFrame(100,{'jawOpen':.7})).weights['jawOpen'],.7)
    def test_stale_capture(self):
        with self.assertRaises(ValueError): performance(1000,capture=FaceFrame(0,{}))
    def test_quality(self): self.assertTrue(assess_rig(list(CHANNELS),2000,10)['accepted']);self.assertFalse(assess_rig([],2000,10)['accepted']); self.assertFalse(assess_track([FaceFrame(0,{}),FaceFrame(200,{})])['accepted'])
    def test_consent(self):
        with self.assertRaises(PermissionError): capture_video('x',Path('x'),Path('y'))
class WorkflowTests(unittest.TestCase):
    def setUp(self): self.brief=Brief('Relic','adventure','Discover the signal')
    def test_manifest(self):
        m=run(self.brief);self.assertEqual(m['status'],'ready_for_human_review');self.assertEqual(m['score'],1);self.assertEqual(len(m['trace']),9);self.assertEqual(len(m['characters']),2)
    def test_bound(self):
        with self.assertRaises(ValueError): Brief('a','x','b',9)
    def test_repair(self):
        m=run(self.brief);m['quests'][0]['next']='bogus'; s=playtest_agent(m);self.assertLess(s['score'],1);r=improvement_agent(s);self.assertEqual(r['status'],'reevaluate');self.assertEqual(playtest_agent(r)['score'],1)
    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)/'db.sqlite'); a=s.create(self.brief); b=s.create(self.brief); self.assertEqual(a,b); self.assertEqual(s.get(a['id']),a); self.assertEqual(s.review(a['id'],'approved','tester')['decision'],'approved');self.assertTrue(s.neighbors(a['id'],'meet-guide'))
    def test_langgraph_optional(self):
        try: import langgraph
        except ImportError: self.skipTest('optional LangGraph is not installed')
        self.assertEqual(run(self.brief,engine='langgraph')['score'],1)
    def test_llm_schema(self):
        client=Mock(); r=client.post.return_value; r.json.return_value={'choices':[{'message':{'content':json.dumps({'setting':'Ruins','character_notes':[{'id':'hero-1','personality':'quiet','motivation':'find a signal'},{'id':'hero-2','personality':'curious','motivation':'fix a beacon'}],'dialogue':[{'line':'Hello.','emotion':'joy'}]})}}]}; m=CreativeDirector('https://example.invalid/v1','model','token',client).enrich(run(self.brief));self.assertEqual(m['creative_enrichment']['status'],'requires_human_review')
    def test_runway_approval(self):
        client=Mock();r=Runway('key',client)
        args=dict(model='configured-model',prompt_image='https://example.invalid/ref.jpg',prompt_text='Establishing shot',duration=5,ratio='1280:720')
        with self.assertRaises(PermissionError): r.submit(**args,approved=False)
        client.post.assert_not_called();client.post.return_value.json.return_value={'id':'task-123'};self.assertEqual(r.submit(**args,approved=True),'task-123');client.post.assert_called_once()
    def test_runway_mesh(self):
        client=Mock();client.post.return_value.json.return_value={'id':'mesh-1'};r=Runway('key',client)
        with self.assertRaises(PermissionError): r.submit_mesh(model='tripo3d_h3_5',approved=False,prompt_text='hero')
        with self.assertRaises(ValueError): r.submit_mesh(model='trellis_2',approved=True,prompt_text='hero')
        self.assertEqual(r.submit_mesh(model='tripo3d_h3_5',approved=True,prompt_text='original hero'),'mesh-1');client.post.assert_called_with('text_to_mesh',json={'model':'tripo3d_h3_5','promptText':'original hero'})
        self.assertEqual(r.submit_mesh(model='trellis_2',approved=True,references=[{'uri':'https://example.invalid/original.png'}]),'mesh-1');client.post.assert_called_with('image_to_mesh',json={'model':'trellis_2','imageUri':'https://example.invalid/original.png'})
        with self.assertRaises(ValueError): r.submit_mesh(model='tripo3d_h3_5',approved=True,references=[{'uri':'https://example.invalid/a','type':'front'},{'uri':'https://example.invalid/b','type':'back'}])
        with self.assertRaises(ValueError): r.submit_mesh(model='hunyuan_3d_3_1_pro',approved=True,references=[{'uri':'https://example.invalid/a','type':'left'}])
    def test_api(self):
        import os
        from fastapi.testclient import TestClient
        from unittest.mock import patch
        from gamegenesis.api import app
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'GENESIS_API_TOKEN':'a'*32,'GENESIS_DB':str(Path(d)/'api.sqlite')}):
            with TestClient(app) as client:
                self.assertEqual(client.get('/health').status_code,200); self.assertEqual(client.post('/v1/productions',json={}).status_code,401)
                headers={'Authorization':'Bearer '+'a'*32}; r=client.post('/v1/productions',headers=headers,json={'title':'Test','genre':'Adventure','premise':'Find signal'}); self.assertEqual(r.status_code,200,r.text); jid=r.json()['id'];self.assertEqual(client.get('/v1/productions/'+jid,headers=headers).status_code,200)
                self.assertEqual(client.post('/v1/face/expression',headers=headers,json={'time_ms':0,'emotion':'joy'}).json()['weights']['mouthSmileLeft'],.9)
if __name__=='__main__': unittest.main()
