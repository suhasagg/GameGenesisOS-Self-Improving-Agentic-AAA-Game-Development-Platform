"""Typed production manifests and bounded, auditable agent workflow."""
from __future__ import annotations
from typing import TypedDict, Any
from dataclasses import dataclass, asdict
from hashlib import sha256
import json, re
from .face import CHANNELS, PRESETS
from .quality import RenderBudget

@dataclass(frozen=True)
class Brief:
    title: str
    genre: str
    premise: str
    character_count: int=2
    target_fps: int=60
    def __post_init__(self):
        for s in (self.title,self.genre,self.premise):
            if not isinstance(s,str) or not s.strip() or len(s)>3000: raise ValueError('brief text required (max 3000 chars)')
        if type(self.character_count) is not int or not 1<=self.character_count<=8 or self.target_fps not in (30,60): raise ValueError('invalid scope')
    @property
    def key(self): return sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()

class State(TypedDict, total=False):
    brief: Brief
    design: dict
    world: dict
    characters: list[dict]
    quests: list[dict]
    face: dict
    cinematic: dict
    optimization: dict
    tests: list[dict]
    trace: list[str]
    revision: int
    score: float
    status: str

ARCHETYPES=[('Aster Vale','Expedition scout','weathered bronze jacket, angular utility armor, short dark hair','calm vigilance'),('Iona Reed','Field engineer','slate technical fabric, amber accent plates, braided hair','curiosity'),('Maren Quinn','Arena champion','matte ceramic protective kit, broad athletic physique, cropped hair','resolve'),('Niko Fen','Archivist','charcoal expedition coat, warm copper fasteners, curly hair','wonder')]

def traced(state: State, name: str, **value): return {**state,**value,'trace':[*state.get('trace',[]),name]}

def game_designer(s:State)->State:
    b=s['brief']; return traced(s,'game_designer',design={'title':b.title,'genre':b.genre,'premise':b.premise,'loop':['explore','discover','choose dialogue','complete objective','unlock route'],'platform_target':'UE5 desktop / console-quality target','controls':{'move':'WASD / left stick','interact':'E / face button','camera':'mouse / right stick'},'scope':'vertical slice'})

def world_builder(s:State)->State:
    return traced(s,'world_builder',world={'zones':[{'id':'arrival','theme':'rain-washed industrial approach','neighbors':['hub']},{'id':'hub','theme':'warm-lit cinematic hall','neighbors':['arrival','ruins']},{'id':'ruins','theme':'overgrown monumental ruins','neighbors':['hub']}],'lighting':{'key':'warm motivated key','fill':'cool bounce','fog':'subtle atmospheric haze'},'art_direction':'Original cinematic realism: detailed fabrics, stylized silhouettes, contrasting warm/cool lighting; no source image or celebrity likeness embedded.'})

def character_director(s:State)->State:
    b=s['brief']; chars=[]
    for i in range(b.character_count):
        name,role,look,mood=ARCHETYPES[i%len(ARCHETYPES)]; cid=f'hero-{i+1}'
        chars.append({'id':cid,'name':name if i<4 else f'{name} Variant {i//4+1}','role':role,'appearance':look,'default_mood':mood,'rig':'ARKit-style 52 curve contract','mesh_source':'original procedural preview or licensed custom rig','materials':['skin translucency','roughness/normal maps','corneal specular','cloth and metal PBR'],'asset_prompt':f'Original non-celebrity fictional {role.lower()}, {look}, realistic anatomy, neutral expression, front and three-quarter views, game-ready sculpt, no franchise logos','face_channels':list(CHANNELS)})
    return traced(s,'character_director',characters=chars)

def narrative_agent(s:State)->State:
    ids=[x['id'] for x in s['characters']]; return traced(s,'narrative_agent',quests=[{'id':'find-signal','zone':'arrival','objective':'Find an abandoned signal beacon','next':'meet-guide'},{'id':'meet-guide','zone':'hub','npc':ids[0],'objective':'Ask about the route','dialogue':[{'line':'You made it. We have a narrow window.','emotion':'neutral'},{'line':'The signal is still alive!','emotion':'joy'},{'line':'Wait. Something moved beyond the gate.','emotion':'fear'}],'next':'enter-ruins'},{'id':'enter-ruins','zone':'ruins','objective':'Recover an artifact and return safely','next':None}])

def face_director(s:State)->State:
    return traced(s,'face_director',face={'mode_priority':['consented captured performance','timed phoneme + emotion','neutral fallback'],'channels':list(CHANNELS),'emotions':list(PRESETS),'sample_rate_hz':60,'capture':'MediaPipe local video or webcam / MetaHuman Animator via Live Link','requirements':['neutral calibration','time alignment','blink preservation','independent L/R curves','gaze','loss decay','morph or control-rig retargeting'],'face_quality_gates':['52/52 channel mapping for full rig','no duplicate target channels','>=90% valid captured frames','max capture gap <=100 ms']})

def cinematic_director(s:State)->State:
    return traced(s,'cinematic_director',cinematic={'shots':[{'id':'wide','camera':'wide establishing shot','duration_s':5},{'id':'close','camera':'85mm closeup, eye-level, shallow depth of field','duration_s':5},{'id':'reaction','camera':'three-quarter reaction to signal','duration_s':5}],'runway':'optional offline cinematic generation, not gameplay or facial rig','approval_required':True})

def graphics_agent(s:State)->State:
    fps=s['brief'].target_fps; budget=RenderBudget(target_fps=fps,gpu_ms=12 if fps==60 else 25)
    return traced(s,'graphics_agent',optimization={'budget':asdict(budget),'frame_budget_ms':1000/fps,'techniques':['Nanite for appropriate static geometry','Lumen scalability profiles','skeletal mesh LODs','hair cards at distant LOD','texture streaming','animation update-rate optimization'],'validation':'collect real GPU/CPU timings in packaged Unreal build; no PS5 performance claim'})

def playtest_agent(s:State)->State:
    zones={x['id']:x for x in s['world']['zones']}; quests=s['quests']; qids={q['id'] for q in quests}; checks=[('quest ids unique',len(qids)==len(quests)),('quest locations exist',all(q['zone'] in zones for q in quests)),('quest links valid',all(q['next'] is None or q['next'] in qids for q in quests)),('world edges valid',all(n in zones for z in zones.values() for n in z['neighbors'])),('face contract complete',set(s['face']['channels'])==set(CHANNELS)),('characters have unique ids',len({c['id'] for c in s['characters']})==len(s['characters']))]
    return traced(s,'playtest_agent',tests=[{'name':n,'passed':ok,'kind':'manifest validation'} for n,ok in checks],score=sum(ok for _,ok in checks)/len(checks))

def improvement_agent(s:State)->State:
    # Bounded, non-destructive repair of manifest links, not self-modifying source code.
    if s['score']==1: return traced(s,'improvement_agent',status='ready_for_human_review')
    if s.get('revision',0)>=2: return traced(s,'improvement_agent',status='failed_quality_gate')
    ids={q['id'] for q in s['quests']}; zones={z['id'] for z in s['world']['zones']}; world={**s['world'],'zones':[{**z,'neighbors':[n for n in z['neighbors'] if n in zones]} for z in s['world']['zones']]}; quests=[{**q,'zone':q['zone'] if q['zone'] in zones else s['world']['zones'][0]['id'],'next':q['next'] if q['next'] in ids else None} for q in s['quests']]
    return traced(s,'improvement_agent',world=world,quests=quests,revision=s.get('revision',0)+1,status='reevaluate')

NODES=[game_designer,world_builder,character_director,narrative_agent,face_director,cinematic_director,graphics_agent,playtest_agent,improvement_agent]
def run(brief:Brief, *, engine:str='native')->dict:
    state:State={'brief':brief,'trace':[],'revision':0}
    if engine=='langgraph':
        from langgraph.graph import StateGraph, START, END
        graph=StateGraph(State)
        for f in NODES: graph.add_node(f.__name__,f)
        graph.add_edge(START,NODES[0].__name__)
        for a,b in zip(NODES,NODES[1:]): graph.add_edge(a.__name__,b.__name__)
        graph.add_conditional_edges('improvement_agent',lambda x:x['status'],{'reevaluate':'playtest_agent','ready_for_human_review':END,'failed_quality_gate':END})
        state=graph.compile().invoke(state,config={'recursion_limit':25})
    elif engine=='native':
        for f in NODES: state=f(state)
        while state['status']=='reevaluate': state=improvement_agent(playtest_agent(state))
    else: raise ValueError('unknown workflow engine')
    return {**state,'brief':asdict(brief),'schema':'genesis.production.v1','id':brief.key,'engine':engine,'asset_generation':'not executed; manifest + local procedural preview provided','revision_history':state['trace']}
