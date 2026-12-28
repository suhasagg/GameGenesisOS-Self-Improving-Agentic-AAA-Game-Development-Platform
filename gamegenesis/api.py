"""Authenticated production-planning API. Start with GENESIS_API_TOKEN set."""
from pathlib import Path
from contextlib import asynccontextmanager
import os, secrets
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from .agents import Brief
from .store import Store
from .face import performance, PRESETS
from .gamebuild import compile_game

@asynccontextmanager
async def lifespan(app):
    token=os.environ.get('GENESIS_API_TOKEN','')
    if len(token)<24: raise RuntimeError('set a random GENESIS_API_TOKEN (>=24 characters)')
    path=Path(os.environ.get('GENESIS_DB','output/genesis.sqlite')); path.parent.mkdir(parents=True,exist_ok=True)
    app.state.token=token; app.state.store=Store(path); yield
app=FastAPI(title='GameGenesisOS',version='0.1.0',lifespan=lifespan)
def auth(authorization:str|None=Header(default=None)):
    if not authorization or not secrets.compare_digest(authorization,'Bearer '+app.state.token): raise HTTPException(401,'unauthorized')

def store(): return app.state.store
class Request(BaseModel):
    title:str=Field(min_length=1,max_length=3000)
    genre:str=Field(min_length=1,max_length=3000)
    premise:str=Field(min_length=1,max_length=3000)
    character_count:int=Field(default=2,ge=1,le=8)
    target_fps:Literal[30,60]=60
    engine:Literal['native','langgraph']='native'
class Review(BaseModel):
    decision:Literal['approved','rejected']
    reviewer:str=Field(min_length=1,max_length=128)
class Expression(BaseModel):
    time_ms:int=Field(ge=0)
    emotion:str='neutral'
    intensity:float=Field(default=1,ge=0,le=1)
    phoneme:str='SIL'
@app.get('/health')
def health(): return {'status':'ok'}
@app.post('/v1/productions',dependencies=[Depends(auth)])
def produce(request:Request):
    data=request.model_dump(); engine=data.pop('engine')
    try: return store().create(Brief(**data),engine)
    except ValueError as e: raise HTTPException(422,str(e))
    except ImportError: raise HTTPException(503,'install agent extra for LangGraph')
@app.get('/v1/productions/{jid}',dependencies=[Depends(auth)])
def get(jid:str):
    result=store().get(jid)
    if not result: raise HTTPException(404,'not found')
    return result
@app.post('/v1/productions/{jid}/review',dependencies=[Depends(auth)])
def review(jid:str,request:Review):
    try: return store().review(jid,request.decision,request.reviewer)
    except KeyError: raise HTTPException(404,'not found')
    except ValueError as e: raise HTTPException(422,str(e))
@app.get('/v1/productions/{jid}/memory/{node}',dependencies=[Depends(auth)])
def memory(jid:str,node:str):
    if not store().get(jid): raise HTTPException(404,'not found')
    return store().neighbors(jid,node)
@app.post('/v1/face/expression',dependencies=[Depends(auth)])
def expression(request:Expression):
    try: return performance(**request.model_dump()).json()
    except ValueError as e: raise HTTPException(422,str(e))

class PlayableRequest(Request):
    seed:int=Field(default=42,ge=0,lt=2**31)
    difficulty:Literal['story','normal','challenge']='normal'
    theme:Literal['auto','industrial','forest','coastal','desert','snow']='auto'
@app.post('/v1/playable-manifest',dependencies=[Depends(auth)])
def playable(request:PlayableRequest):
    data=request.model_dump();options={k:data.pop(k) for k in ('seed','difficulty','theme','engine')}
    try:
        config,report=compile_game(Brief(**data),**options)
        return {'config':config,'report':report}
    except ValueError as e:raise HTTPException(422,str(e))
    except ImportError:raise HTTPException(503,'install agent extra for LangGraph')

class AAARequest(PlayableRequest):
    profile:Literal["quality30","performance60","cinematic"]="performance60"
@app.post("/v1/aaa-plan",dependencies=[Depends(auth)])
def aaa_plan(request:AAARequest):
    from .aaa import graphics_plan
    data=request.model_dump();profile=data.pop("profile")
    options={k:data.pop(k) for k in ("seed","difficulty","theme","engine")}
    try:
        game,_=compile_game(Brief(**data),**options)
        return graphics_plan(profile,game)
    except ValueError as e:raise HTTPException(422,str(e))
    except ImportError:raise HTTPException(503,"install agent extra for LangGraph")
