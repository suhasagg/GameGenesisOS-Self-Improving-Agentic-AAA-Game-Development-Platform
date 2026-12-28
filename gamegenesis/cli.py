import argparse,json
from pathlib import Path
from .agents import Brief,run
from .face import performance,FaceFrame
from .capture import capture_video
from .quality import assess_track

def main():
    ap=argparse.ArgumentParser(prog='genesis'); sub=ap.add_subparsers(dest='cmd',required=True)
    p=sub.add_parser('plan'); p.add_argument('brief',type=Path); p.add_argument('output',type=Path); p.add_argument('--engine',choices=['native','langgraph'],default='native'); p.add_argument('--llm',action='store_true')
    p=sub.add_parser('face-demo'); p.add_argument('output',type=Path)
    p=sub.add_parser('capture'); p.add_argument('source'); p.add_argument('model',type=Path); p.add_argument('output',type=Path); p.add_argument('--camera',action='store_true'); p.add_argument('--consent',action='store_true'); p.add_argument('--seconds',type=int,default=30)
    p=sub.add_parser('validate-face'); p.add_argument('input',type=Path)
    p=sub.add_parser('runway-mesh'); p.add_argument('model'); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--prompt'); g.add_argument('--views',type=Path); p.add_argument('--approve-paid',action='store_true')
    p=sub.add_parser('runway-wait'); p.add_argument('task_id'); p.add_argument('--timeout',type=int,default=300)
    p=sub.add_parser('build-game'); p.add_argument('brief',type=Path); p.add_argument('destination',type=Path); p.add_argument('--seed',type=int,default=42); p.add_argument('--engine',choices=['native','langgraph'],default='native'); p.add_argument('--difficulty',choices=['story','normal','challenge'],default='normal'); p.add_argument('--theme',choices=['auto','industrial','forest','coastal','desert','snow'],default='auto'); p.add_argument('--character-glb',type=Path); p.add_argument('--face-track',type=Path); p.add_argument('--face-consent',action='store_true'); p.add_argument('--playtest',action='store_true'); p.add_argument('--improve',action='store_true'); p.add_argument('--godot',default='godot')
    p=sub.add_parser('playtest-game'); p.add_argument('project',type=Path); p.add_argument('--godot',default='godot'); p.add_argument('--improve',action='store_true')
    p=sub.add_parser('pack-game'); p.add_argument('project',type=Path); p.add_argument('destination',type=Path); p.add_argument('--godot',default='godot')
    p=sub.add_parser('export-game'); p.add_argument('project',type=Path); p.add_argument('destination',type=Path); p.add_argument('--godot',default='godot'); p.add_argument('--preset',choices=['Linux','Windows','Web'],default='Linux')
    p=sub.add_parser('inspect-glb'); p.add_argument('input',type=Path)
    p=sub.add_parser('build-aaa'); p.add_argument('game',type=Path); p.add_argument('destination',type=Path); p.add_argument('--catalog',type=Path); p.add_argument('--profile',choices=['quality30','performance60','cinematic'],default='performance60'); p.add_argument('--strict',action='store_true'); p.add_argument('--face-plugin',type=Path)
    p=sub.add_parser('inspect-aaa-asset'); p.add_argument('input',type=Path)
    p=sub.add_parser('profile-aaa'); p.add_argument('csv',type=Path); p.add_argument('--profile',choices=['quality30','performance60','cinematic'],default='performance60'); p.add_argument('--hardware',required=True); p.add_argument('--build',required=True)
    p=sub.add_parser('improve-graphics', help='Render and compare bounded Cycles quality candidates')
    p.add_argument('scene',type=Path); p.add_argument('destination',type=Path)
    p.add_argument('--reference-dir',type=Path); p.add_argument('--frames',type=int,nargs='+',default=[1])
    p.add_argument('--width',type=int,default=640); p.add_argument('--height',type=int,default=360)
    p.add_argument('--samples',type=int,default=8); p.add_argument('--bounces',type=int,default=4)
    p.add_argument('--denoise',action='store_true'); p.add_argument('--max-candidates',type=int,default=4)
    p.add_argument('--budget-seconds',type=int,default=600); p.add_argument('--candidate-timeout',type=int,default=180)
    p.add_argument('--threads',type=int,default=4); p.add_argument('--blender',default='blender')
    p=sub.add_parser('select-ue-graphics', help='Rank aligned UE captures with measured performance gates')
    p.add_argument('manifest',type=Path); p.add_argument('--output',type=Path)
    args=ap.parse_args()
    if args.cmd=='improve-graphics':
        from .graphics import improve_graphics,RenderProfile
        r=improve_graphics(args.scene,args.destination,reference_dir=args.reference_dir,frames=args.frames,
                           width=args.width,height=args.height,baseline=RenderProfile(args.samples,args.bounces,args.denoise),
                           max_candidates=args.max_candidates,budget_seconds=args.budget_seconds,
                           candidate_timeout=args.candidate_timeout,threads=args.threads,blender=args.blender)
        print(json.dumps({'report':str(args.destination/'report.json'),'selected':r['selected'],
                          'improved':r['improved'],'reference_error_reduction':r['reference_error_reduction']},indent=2));return
    if args.cmd=='select-ue-graphics':
        from .graphics import select_ue_captures
        r=select_ue_captures(args.manifest)
        if args.output:
            with args.output.open('x',encoding='utf-8') as f:json.dump(r,f,indent=2)
        print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
    if args.cmd=='build-aaa':
        from .aaa import compile_aaa
        r=compile_aaa(args.game,args.destination,catalog=args.catalog,profile=args.profile,strict=args.strict,face_plugin=args.face_plugin)
        print(json.dumps({'destination':str(args.destination),'gate':r['gate'],'engine_verified':False},indent=2));return
    if args.cmd=='inspect-aaa-asset':
        from .aaa import inspect_asset
        print(json.dumps(inspect_asset(args.input),indent=2));return
    if args.cmd=='profile-aaa':
        from .aaa import assess_performance
        r=assess_performance(args.csv,args.profile,hardware=args.hardware,build=args.build)
        print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
    if args.cmd=='plan':
        result=run(Brief(**json.loads(args.brief.read_text())),engine=args.engine)
        if args.llm:
            from .llm import CreativeDirector
            result=CreativeDirector.from_env().enrich(result)
    elif args.cmd=='face-demo':
        seq=['neutral','joy','surprise','anger','sadness','fear','disgust','neutral']; frames=[]
        for i in range(480):
            sec=i/60; segment=int(sec); t=sec-segment; a=performance(round(i*1000/60),seq[segment],min(1,t*4,(1-t)*4)); frames.append(a.json())
        result={'schema':'genesis.face.v1','source':'synthetic-expression-demo','frames':frames}
    elif args.cmd=='capture': print(capture_video(args.source,args.model,args.output,max_seconds=args.seconds,camera=args.camera,consent=args.consent)); return
    elif args.cmd=='runway-mesh':
        if not args.approve_paid: ap.error('explicit --approve-paid required; authorized images only')
        from .runway import Runway
        print(Runway().submit_mesh(model=args.model,approved=True,prompt_text=args.prompt,references=json.loads(args.views.read_text()) if args.views else None)); return
    elif args.cmd=='build-game':
        from .gamebuild import build_game,engine_playtest,improve_game
        if args.improve and not args.playtest: ap.error('--improve requires --playtest')
        report=build_game(Brief(**json.loads(args.brief.read_text())),args.destination,seed=args.seed,engine=args.engine,difficulty=args.difficulty,theme=args.theme,hero_glb=args.character_glb,face_track=args.face_track,face_consent=args.face_consent)
        print(json.dumps({'project':str(args.destination),'layout':report['layout_validation']},indent=2))
        if args.playtest:
            outcome=improve_game(args.destination,godot=args.godot) if args.improve else engine_playtest(args.destination,godot=args.godot)
            (args.destination/'playtest-report.json').write_text(json.dumps(outcome,indent=2));print(json.dumps(outcome,indent=2))
            if not outcome['passed']:raise SystemExit(1)
        return
    elif args.cmd=='playtest-game':
        from .gamebuild import engine_playtest,improve_game
        result=improve_game(args.project,godot=args.godot) if args.improve else engine_playtest(args.project,godot=args.godot)
        print(json.dumps(result,indent=2));raise SystemExit(0 if result['passed'] else 1)
    elif args.cmd=='pack-game':
        from .gamebuild import pack_game
        print(pack_game(args.project,args.destination,godot=args.godot));return
    elif args.cmd=='export-game':
        from .gamebuild import export_game
        print(export_game(args.project,args.destination,godot=args.godot,preset=args.preset));return
    elif args.cmd=='inspect-glb':
        from .gamebuild import inspect_glb
        print(json.dumps(inspect_glb(args.input),indent=2));return
    elif args.cmd=='runway-wait':
        from .runway import Runway
        print(json.dumps(Runway().wait(args.task_id,args.timeout),indent=2)); return
    else:
        data=json.loads(args.input.read_text()); print(json.dumps(assess_track([FaceFrame(**f) for f in data['frames']]),indent=2)); return
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(result,indent=2)); print(args.output)
if __name__=='__main__': main()
