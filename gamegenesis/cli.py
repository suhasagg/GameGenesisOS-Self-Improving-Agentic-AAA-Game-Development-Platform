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
    args=ap.parse_args()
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
    elif args.cmd=='runway-wait':
        from .runway import Runway
        print(json.dumps(Runway().wait(args.task_id,args.timeout),indent=2)); return
    else:
        data=json.loads(args.input.read_text()); print(json.dumps(assess_track([FaceFrame(**f) for f in data['frames']]),indent=2)); return
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(result,indent=2)); print(args.output)
if __name__=='__main__': main()
