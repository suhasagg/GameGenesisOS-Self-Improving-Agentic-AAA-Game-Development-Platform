"""SQLite manifest and review repository; durable idempotency and graph memory."""
import json, sqlite3
from pathlib import Path
from contextlib import contextmanager
from hashlib import sha256
from datetime import datetime, timezone
from .agents import Brief,run

class Store:
    def __init__(self,path:Path|str):
        self.path=str(path)
        with self.connection() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,request TEXT NOT NULL,manifest TEXT NOT NULL,created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY REFERENCES jobs(id),decision TEXT NOT NULL,reviewer TEXT NOT NULL,updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS nodes(job TEXT NOT NULL REFERENCES jobs(id),id TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(job,id));
CREATE TABLE IF NOT EXISTS edges(job TEXT NOT NULL REFERENCES jobs(id),src TEXT NOT NULL,dst TEXT NOT NULL,rel TEXT NOT NULL,PRIMARY KEY(job,src,dst,rel),FOREIGN KEY(job,src) REFERENCES nodes(job,id),FOREIGN KEY(job,dst) REFERENCES nodes(job,id));''')
    @contextmanager
    def connection(self):
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA journal_mode=WAL')
            with c: yield c
        finally: c.close()
    def create(self,brief:Brief,engine='native'):
        jid=sha256(f'{brief.key}:{engine}'.encode()).hexdigest(); result=run(brief,engine=engine); result['id']=jid
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE'); old=c.execute('SELECT manifest FROM jobs WHERE id=?',(jid,)).fetchone()
            if old: return json.loads(old[0])
            c.execute('INSERT INTO jobs VALUES (?,?,?,?)',(jid,json.dumps(result['brief']),json.dumps(result),datetime.now(timezone.utc).isoformat()))
            for kind,values in [('character',result['characters']),('zone',result['world']['zones']),('quest',result['quests'])]:
                c.executemany('INSERT INTO nodes VALUES (?,?,?,?)',[(jid,v['id'],kind,json.dumps(v)) for v in values])
            for zone in result['world']['zones']:
                for n in zone['neighbors']: c.execute('INSERT INTO edges VALUES (?,?,?,?)',(jid,zone['id'],n,'adjacent'))
            for q in result['quests']:
                c.execute('INSERT INTO edges VALUES (?,?,?,?)',(jid,q['id'],q['zone'],'located_at'))
                for label,target in [('next',q.get('next')),('npc',q.get('npc'))]:
                    if target: c.execute('INSERT INTO edges VALUES (?,?,?,?)',(jid,q['id'],target,label))
        return result
    def get(self,jid):
        with self.connection() as c:
            row=c.execute('SELECT manifest FROM jobs WHERE id=?',(jid,)).fetchone()
            return json.loads(row[0]) if row else None
    def review(self,jid,decision,reviewer):
        if decision not in ('approved','rejected') or not reviewer.strip() or len(reviewer)>128: raise ValueError('invalid review')
        if not self.get(jid): raise KeyError(jid)
        if decision=='approved' and self.get(jid)['status']!='ready_for_human_review': raise ValueError('quality gate failed')
        with self.connection() as c:
            c.execute('INSERT INTO reviews VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET decision=excluded.decision,reviewer=excluded.reviewer,updated=excluded.updated',(jid,decision,reviewer,datetime.now(timezone.utc).isoformat()))
        return {'id':jid,'decision':decision,'reviewer':reviewer}
    def neighbors(self,jid,node):
        with self.connection() as c:
            return [{'rel':r,'node':json.loads(p)} for r,p in c.execute('SELECT e.rel,n.payload FROM edges e JOIN nodes n ON n.job=e.job AND n.id=e.dst WHERE e.job=? AND e.src=? ORDER BY e.rel,n.id',(jid,node))]
