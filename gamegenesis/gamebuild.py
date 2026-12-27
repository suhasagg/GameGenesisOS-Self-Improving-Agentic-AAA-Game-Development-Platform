"""Compile reviewable production manifests into deterministic, playable 3D projects."""
from __future__ import annotations
import hashlib, json, math, random, shutil, struct, subprocess, tempfile
from collections import deque
from pathlib import Path
from typing import Any
from .agents import Brief, run
from .face import PRESETS, CHANNELS, FaceFrame, validate_track

TEMPLATE=Path(__file__).parent/'runtime'/'godot'
ZONES=[('arrival',0,'industrial'),('hub',-26,'expedition'),('ruins',-57,'ruins')]
PALETTES={
    'industrial':{'sky':'273a49','fog':'526e75','ground':'333f42','road':'536368','stone':'606b63','foliage':'375b47','sun':'ffd6af'},
    'forest':{'sky':'31483d','fog':'69847a','ground':'37483c','road':'65786a','stone':'777d62','foliage':'294e35','sun':'ffe0a1'},
    'coastal':{'sky':'3f5465','fog':'7499a5','ground':'525b5b','road':'849092','stone':'737c7a','foliage':'44634c','sun':'ffcead'},
    'desert':{'sky':'80674d','fog':'987f66','ground':'927551','road':'b59c72','stone':'897858','foliage':'75805b','sun':'ffdf9b'},
    'snow':{'sky':'778c9a','fog':'b2c4cc','ground':'9eaab1','road':'c2ccd1','stone':'718897','foliage':'4d6865','sun':'e6f3ff'}}
def select_theme(brief:Brief,theme:str)->str:
    if theme!='auto':
        if theme not in PALETTES:raise ValueError('unknown environment theme')
        return theme
    text=(brief.genre+' '+brief.premise).lower()
    for key,words in [('snow',('snow','arctic','ice','glacier')),('desert',('desert','dune','sandy')),('coastal',('coast','ocean','island','sea ')),('forest',('forest','jungle','woodland'))]:
        if any(word in text for word in words):return key
    return 'industrial'

def _reachable(start:tuple[int,int],goal:tuple[int,int],props:list[dict])->bool:
    """Grid clearance check with player radius; actual engine tests additionally exercise movement."""
    def legal(x,z):
        return -9<=x<=9 and -73<=z<=12 and not any(abs(x-p['x'])<=p['width']/2+.5 and abs(z-p['z'])<=p['depth']/2+.5 for p in props if p['collider'])
    if not legal(*start) or not legal(*goal): return False
    q=deque([start]); visited={start}
    while q:
        x,z=q.popleft()
        if (x,z)==goal:return True
        for p in ((x+1,z),(x-1,z),(x,z+1),(x,z-1)):
            if p not in visited and legal(*p):visited.add(p);q.append(p)
    return False

def assess_layout(config:dict)->dict:
    points=[tuple(config['spawn']),*(tuple(config['markers'][k]) for k in ('beacon','guide','relic','extract'))]
    props=config['props']; checks={'route_reachable':all(_reachable(a,b,props) for a,b in zip(points,points[1:])), 'obstacle_budget':len(props)<=100,'npc_reachable':_reachable(points[0],points[2],props),'enemy_budget':1<=len(config['enemies'])<=4,'destination_clearance':all(_reachable(p,p,props) for p in points),'quest_order':config['objective_ids']==['beacon','guide','defeat','relic','extract']}
    return {'checks':checks,'score':sum(checks.values())/len(checks),'passed':all(checks.values())}

def compile_game(brief:Brief,*,seed:int=42,engine:str='native',difficulty:str='normal',theme:str='auto')->tuple[dict,dict]:
    if type(seed) is not int or not 0<=seed<2**31: raise ValueError('seed out of range')
    if difficulty not in ('story','normal','challenge'): raise ValueError('invalid difficulty')
    manifest=run(brief,engine=engine)
    if manifest['status']!='ready_for_human_review':raise ValueError('manifest quality gate failed')
    rng=random.Random(seed); props=[]; visual_theme=select_theme(brief,theme)
    # Level assembly agent: seeded scenery on the sides of a walkable corridor.
    for zone,z,theme in ZONES:
        for side in (-1,1):
            for i in range(7):
                if theme=='industrial':kind=rng.choice(['rock','tree','pillar'] if visual_theme in ('forest','snow','desert') else ['crate','pillar','barrel'])
                elif theme=='expedition':kind=rng.choice(['crate','pillar','lamp'])
                else:kind=rng.choice(['ruin','tree','rock'])
                props.append({'kind':kind,'zone':zone,'x':round(side*rng.uniform(4.5,8.8),2),'z':round(z+ rng.uniform(-9.8,9.8),2),'width':round(rng.uniform(.8,1.6),2),'depth':round(rng.uniform(.8,1.6),2),'height':round(rng.uniform(1.0,3.8),2),'rotation':round(rng.uniform(-math.pi,math.pi),3),'collider':True})
    hp,damage,n=(45,6,1) if difficulty=='story' else (65,10,2) if difficulty=='normal' else (90,15,3)
    # A single-character brief still receives an original guide NPC to keep the loop playable.
    chars=manifest['characters']; guide=chars[1] if len(chars)>1 else {'name':'Field guide','role':'Expedition guide','id':'guide'}
    q=manifest['quests']; dialog=next((x.get('dialogue',[]) for x in q if x.get('dialogue')),[])
    config={'schema':'genesis.playable.v1','title':brief.title,'genre':brief.genre,'premise':brief.premise,'seed':seed,'difficulty':difficulty,'theme':visual_theme,'palette':PALETTES[visual_theme],'manifest_id':manifest['id'],'spawn':[0,9],'world_bounds':[-10,10,-74,13],'zones':[{'id':a,'z':b,'theme':c} for a,b,c in ZONES], 'markers':{'beacon':[0,1],'guide':[0,-23],'relic':[0,-65],'extract':[0,-27]},'guide':{'name':guide['name'],'role':guide['role'],'dialogue':dialog},'hero':{'name':chars[0]['name']},'enemies':[{'id':f'drone-{i+1}','x':(-1 if i%2==0 else 1)*(1.6+i*.3),'z':-47-i*5,'hp':hp,'damage':damage} for i in range(n)],'objective_ids':['beacon','guide','defeat','relic','extract'],'objectives':[q[0]['objective'],q[1]['objective'],'Disable the guardian drones',q[-1]['objective'],'Return to the expedition hub'],'face_presets':PRESETS,'props':props,'budget':manifest['optimization']['budget'],'player':{'max_hp':100,'walk_speed':5.5,'attack_damage':35,'heal_amount':40},'review_required':True}
    revisions=[]
    for attempt in range(3):
        assessment=assess_layout(config);revisions.append({'attempt':attempt,'assessment':assessment})
        if assessment['passed']:break
        # Bounded repair removes only scenery intruding into the clear traversal strip.
        if attempt<2:config['props']=[p for p in config['props'] if abs(p['x'])>3.5 and len(config['props'])<=100]
    if not assessment['passed']:raise ValueError('playable layout failed quality gate')
    return config,{'schema':'genesis.game-build.v1','manifest':manifest,'build_agents':['level_assembly','gameplay_rules','navigation_auditor','bounded_layout_improvement'],'seed':seed,'layout_revisions':revisions,'layout_validation':assessment,'engine_runtime':'Godot 4','verified_console_performance':False}

def inspect_glb(path:Path)->dict:
    """Bounded GLB structure audit; no mesh decoding or trust in provider quality claims."""
    if not path.is_file() or path.suffix.lower()!='.glb' or not 20<=path.stat().st_size<=100*1024*1024:raise ValueError('supply an authorized GLB up to 100 MiB')
    with path.open('rb') as f:
        magic,version,total=struct.unpack('<4sII',f.read(12));length,kind=struct.unpack('<II',f.read(8))
        if magic!=b'glTF' or version!=2 or total!=path.stat().st_size or kind!=0x4e4f534a or length>min(total-20,8*1024*1024):raise ValueError('invalid GLB header/JSON chunk')
        doc=json.loads(f.read(length))
    if not isinstance(doc,dict) or doc.get('asset',{}).get('version')!='2.0':raise ValueError('not glTF 2.0')
    for resource in doc.get('buffers',[])+doc.get('images',[]):
        if resource.get('uri'):raise ValueError('external/data URI resources are not accepted in self-contained GLB imports')
    names=set();morphs=0;triangles=0;accessors=doc.get('accessors',[])
    for mesh in doc.get('meshes',[]):
        names.update(str(x) for x in mesh.get('extras',{}).get('targetNames',[]))
        for prim in mesh.get('primitives',[]):
            morphs+=len(prim.get('targets',[])); index=prim.get('indices',prim.get('attributes',{}).get('POSITION',-1))
            if prim.get('mode',4)==4 and isinstance(index,int) and 0<=index<len(accessors):triangles+=int(accessors[index].get('count',0))//3
    return {'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'triangles':triangles,'skin_count':len(doc.get('skins',[])),'morph_target_count':morphs,'canonical_channels':sorted(set(CHANNELS)&names),'missing_channels':sorted(set(CHANNELS)-names),'quality_verified':False}

def build_game(brief:Brief, destination:Path,*,seed:int=42,engine:str='native',difficulty:str='normal',theme:str='auto',hero_glb:Path|None=None,face_track:Path|None=None,face_consent:bool=False)->dict:
    config,report=compile_game(brief,seed=seed,engine=engine,difficulty=difficulty,theme=theme)
    dest=destination.resolve()
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):raise FileExistsError('destination must be absent or empty; refusing to overwrite existing projects')
    asset_metrics=inspect_glb(hero_glb) if hero_glb else None
    normalized_track=None
    if face_track:
        if not face_track.is_file() or face_track.stat().st_size>32*1024*1024:raise ValueError('face track must be local and <=32 MiB')
        raw=json.loads(face_track.read_text())
        if raw.get('schema')!='genesis.face.v1' or not isinstance(raw.get('frames'),list) or not 1<=len(raw['frames'])<=72000:raise ValueError('invalid facial track')
        source=raw.get('source')
        if source not in ('synthetic-expression-demo','consented-performance'):raise ValueError('unknown facial track provenance')
        if source=='consented-performance' and not face_consent:raise PermissionError('explicit performer consent for game use required')
        frames=validate_track([FaceFrame(**f) for f in raw['frames']])
        normalized_track={'schema':'genesis.face.v1','source':source,'frames':[f.json() for f in frames]}
        report['face_track']={'source':source,'frames':len(frames),'duration_ms':frames[-1].time_ms-frames[0].time_ms}
    dest.mkdir(parents=True,exist_ok=True)
    shutil.copytree(TEMPLATE,dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.godot','*.uid','*.import'))
    (dest/'game.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
    (dest/'build-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if hero_glb:
        (dest/'assets').mkdir(exist_ok=True);shutil.copyfile(hero_glb,dest/'assets'/'character.glb');report['imported_asset']=asset_metrics
    if normalized_track:
        (dest/'assets').mkdir(exist_ok=True);(dest/'assets'/'face-track.json').write_text(json.dumps(normalized_track,separators=(',',':')))
    (dest/'build-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report

def engine_playtest(project:Path,*,godot:str='godot',timeout:int=60)->dict:
    root=project.resolve();exe=shutil.which(godot)
    if not exe:raise RuntimeError('Godot 4 executable not found')
    if not (root/'project.godot').is_file():raise ValueError('not a playable Godot project')
    if (root/'assets'/'character.glb').exists():
        imported=subprocess.run([exe,'--headless','--path',str(root),'--editor','--import'],capture_output=True,text=True,timeout=timeout)
        if imported.returncode:raise RuntimeError('Godot asset import failed: '+imported.stderr[-1500:])
    with tempfile.TemporaryDirectory() as td:
        out=Path(td)/'report.json'; command=[exe,'--headless','--path',str(root),'--fixed-fps','60','--','--playtest','--report',str(out)]
        p=subprocess.run(command,capture_output=True,text=True,timeout=timeout)
        if not out.is_file():raise RuntimeError(f'engine playtest failed ({p.returncode}): {p.stdout[-2000:]} {p.stderr[-2000:]}')
        result=json.loads(out.read_text()); result['engine_stdout']=p.stdout[-1000:]; result['exit_code']=p.returncode; result['passed']=bool(result.get('passed')) and p.returncode==0;return result

def export_game(project:Path,destination:Path,*,godot:str='godot',preset:str='Linux'):
    exe=shutil.which(godot);root=project.resolve();out=destination.resolve()
    if not exe:raise RuntimeError('Godot is not installed')
    if not (root/'project.godot').is_file() or out.exists():raise ValueError('invalid project or existing output')
    if preset not in ('Linux','Windows','Web'):raise ValueError('unsupported preset')
    out.parent.mkdir(parents=True,exist_ok=True)
    # Godot export templates must be installed by the operator. Export only source/project supplied by user.
    p=subprocess.run([exe,'--headless','--path',str(root),'--export-release',preset,str(out)],capture_output=True,text=True,timeout=180)
    if p.returncode or not out.is_file():raise RuntimeError('Godot export failed; install matching export templates. '+p.stderr[-1500:]+' '+p.stdout[-1500:])
    return out


def pack_game(project:Path,destination:Path,*,godot:str='godot')->Path:
    exe=shutil.which(godot);root=project.resolve();out=destination.resolve()
    if not exe:raise RuntimeError('Godot is not installed')
    if not (root/'project.godot').is_file() or out.exists() or out.suffix.lower()!='.pck':raise ValueError('valid project and fresh .pck path required')
    out.parent.mkdir(parents=True,exist_ok=True)
    p=subprocess.run([exe,'--headless','--path',str(root),'--export-pack','Linux',str(out)],capture_output=True,text=True,timeout=180)
    if p.returncode or not out.is_file():raise RuntimeError('PCK export failed '+p.stderr[-1500:]+' '+p.stdout[-1500:])
    return out

def improve_game(project:Path,*,godot:str='godot',max_revisions:int=2)->dict:
    """Evaluate real engine runs; bounded, explicit game-data repairs only."""
    if not 0<=max_revisions<=2:raise ValueError('max revisions must be 0-2')
    config_path=project/'game.json';config=json.loads(config_path.read_text());history=[]
    for i in range(max_revisions+1):
        result=engine_playtest(project,godot=godot);history.append({'revision':i,'result':result})
        if result['passed'] or i==max_revisions:break
        checks=result.get('checks',{})
        # Never mask save/engine/rig failures with a balance change. Only repair gameplay reachability / combat.
        if result.get('reason')!='timeout or player defeated':break
        if not checks.get('combat') or not checks.get('all_guardians_defeated'):
            for enemy in config['enemies']:
                enemy['damage']=max(3,int(enemy['damage']*.75));enemy['hp']=max(35,int(enemy['hp']*.8))
        else:config['props']=[p for p in config['props'] if abs(p['x'])>4.5]
        if not assess_layout(config)['passed']:raise RuntimeError('candidate failed layout gate')
        temp=config_path.with_suffix('.tmp');temp.write_text(json.dumps(config,indent=2));temp.replace(config_path)
    report={'schema':'genesis.engine-improvement.v1','passed':history[-1]['result']['passed'],'history':history,'review_required':True};(project/'playtest-report.json').write_text(json.dumps(report,indent=2));return report
