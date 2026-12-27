"""Explicit local Unreal packaging adapter; requires an already configured UE game project.
No console deployment, credentials, remote execution or SDK download is performed.
"""
import argparse, subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('runuat',type=Path);p.add_argument('project',type=Path);p.add_argument('output',type=Path);p.add_argument('--platform',choices=['Linux','Win64','Mac'],default='Linux');p.add_argument('--config',choices=['Development','Shipping'],default='Development');args=p.parse_args()
    runuat=args.runuat.resolve();project=args.project.resolve();out=args.output.resolve()
    if not runuat.is_file() or not project.is_file() or project.suffix!='.uproject':p.error('local RunUAT and .uproject files are required')
    if out.exists():p.error('output must be a fresh path')
    out.parent.mkdir(parents=True,exist_ok=True)
    command=[str(runuat),'BuildCookRun','-project='+str(project),'-platform='+args.platform,'-clientconfig='+args.config,'-build','-cook','-stage','-pak','-archive','-archivedirectory='+str(out),'-unattended','-nop4']
    subprocess.run(command,check=True)
if __name__=='__main__':main()
