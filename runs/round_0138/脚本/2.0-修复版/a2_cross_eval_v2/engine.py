"""Flash-only, content-addressed local replay. One model and endpoint for the complete paired run."""
from __future__ import annotations
import hashlib, os, time, json, sqlite3, threading, sys, re, csv
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import httpx

from probe import ROOT, OUT, body, post, NATIVE, NATIVE_FLASH
V1 = ROOT/'脚本/2.0-修复版/a2_evidence_gate_v1'
sys.path.insert(0,str(V1))
from frozen import check, digest, load, filehash, common, judge, LABELS, HOLD, LOLD
from flash import grade
LOCAL = OUT/'local'
DS = LOCAL/'public'
PREV = ROOT/'outputs/a2_evidence_gate_flash_v1'
MODEL = NATIVE_FLASH
LOCK = threading.RLock()
DROP = "I don't have enough information to determine that from the available records."
TOK = ('prompt_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens','completion_tokens')
ACTIVE = {}


def jsondump(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))


def write(path, data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp = path.with_suffix('.'+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n',encoding='utf8',newline='\n')
    tmp.replace(path)


def freeze(path, data):
    if path.exists():
        check(load(path)==data, "Protocol has changed: "+str(path))
    else:
        write(path,data)


def table(path, rows):
    check(len(rows)>0, "Empty table")
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def estimate(usage):
    return (usage.get('prompt_cache_miss_tokens',0)+.02*usage.get('prompt_cache_hit_tokens',0)+4*usage.get('completion_tokens',0))/1e6


def dbpath(name):
    check(re.fullmatch(r'[A-Za-z0-9_-]+',name),'Unsafe run name')
    return LOCAL/(name+'.sqlite3')


def open_cache(name, readonly=False):
    f=dbpath(name)
    if readonly:
        return sqlite3.connect(f.as_uri()+'?mode=ro',uri=True,timeout=60,check_same_thread=False)
    db=sqlite3.connect(f,check_same_thread=False,timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS replies (k TEXT PRIMARY KEY, cid TEXT, stage TEXT, model TEXT, txt TEXT, finish TEXT, usage TEXT);
    CREATE TABLE IF NOT EXISTS events (k TEXT, cid TEXT, arm TEXT, stage TEXT, ts TEXT, model TEXT, ok INTEGER, finish TEXT, usage TEXT, error TEXT, ms INTEGER);
    CREATE TABLE IF NOT EXISTS evaluations (cid TEXT, arm TEXT, record TEXT, PRIMARY KEY(cid,arm));
    """)
    return db


class Engine:
    def __init__(self,name,offline=False):
        self.name=name
        self.db=open_cache(name,readonly=offline)
        self.offline=offline
        self.client=None if offline else httpx.Client(timeout=httpx.Timeout(170,connect=15),follow_redirects=False,
                         limits=httpx.Limits(max_keepalive_connections=45,max_connections=90))
        self.key='' if offline else os.environ['DEEPSEEK_API_KEY']
        self.usage=Counter()
        self.fail=Counter()
        self.stop=threading.Event()
        self.count=0
        probe=load(OUT/'preflight.json')[-1]
        check(probe['model']==MODEL and probe['returned']==MODEL and probe['ok'], 'Missing native Flash preflight')

    def __enter__(self):return self
    def __exit__(self,*a):
        if self.client:self.client.close()
        self.db.close()

    def sql(self,command,*args):
        with LOCK:
            return self.db.execute(command,args).fetchall()

    def get(self,cid,arm):
        out=self.sql('SELECT record FROM evaluations WHERE cid=? AND arm=?',cid,arm)
        return json.loads(out[0][0]) if out else None

    def put(self,record):
        with LOCK,self.db:
            self.db.execute('INSERT INTO evaluations VALUES(?,?,?)',(record['case'],record['arm'],jsondump(record)))

    def event(self,info,text=None):
        usage=info[8]
        with LOCK,self.db:
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?)",(*info[:8],jsondump(usage),*info[9:]))
            if text is not None:
                self.db.execute("INSERT OR IGNORE INTO replies VALUES(?,?,?,?,?,?,?)",
                                (info[0],info[1],info[3],info[5],text,info[7],jsondump(usage)))
                self.count+=1
            self.usage.update(usage)
            if info[9]:self.fail[info[9]]+=1

    def state(self):
        return f"calls={self.count} cost_est={estimate(self.usage):.3f} retries={sum(self.fail.values())}"


class API:
    def __init__(self,engine,cid,arm):
        self.e,self.cid,self.arm=engine,cid,arm
        self.calls=[]

    def ask(self,purpose,prompt,maximum,decode=str,*,as_json=False,thinking=False):
        check(not thinking,'Flash non-thinking evaluation only')
        req=body(MODEL,prompt,maximum,as_json)
        if isinstance(prompt,list):
            check([m['role'] for m in prompt]==['system','user'] and all(isinstance(m['content'],str) for m in prompt),'Unexpected roles')
            req['messages']=prompt
        key=digest(jsondump([self.cid,NATIVE,req]))
        self.calls.append(dict(stage=purpose,key=key))
        cached=self.e.sql('SELECT model,txt FROM replies WHERE k=?',key)
        if cached:
            check(cached[0][0]==MODEL,"Model mismatch")
            return decode(cached[0][1])
        if purpose.startswith('beam_judge') and not self.e.offline:
            invalid=self.e.sql("SELECT COUNT(*) FROM events WHERE k=? AND error='ValueError_200'",key)
            if invalid[0][0]>=4:raise RuntimeError(purpose+' ValueError_200')
        if purpose in ('audit_evidence','audit_evidence_compact','audit_evidence_map','coverage','coverage_compact','coverage_map','attributes_retry') and not self.e.offline:
            invalid=self.e.sql("SELECT COUNT(*) FROM events WHERE k=? AND error='JSONDecodeError_200'",key)
            if invalid[0][0]>=4:raise RuntimeError(purpose+' JSONDecodeError_200')
        if self.e.offline:
            events=self.e.sql('SELECT error FROM events WHERE k=? AND ok=0 ORDER BY rowid DESC LIMIT 1',key)
            if events:raise RuntimeError(purpose+" "+events[0][0])
            raise RuntimeError("missing cache "+purpose)
        for attempt in range(4):
            if self.e.stop.is_set():raise RuntimeError("stopped")
            usage,finish,error,code={},None,None,None
            ts=datetime.now(timezone.utc).isoformat()
            t=time.monotonic()
            text=None
            try:
                r=post(self.e.client,NATIVE,self.e.key,req)
                code=r.status_code
                if code in (401,402,403):
                    self.e.stop.set()
                r.raise_for_status()
                d=r.json()
                if d.get('model')!=MODEL:
                    self.e.stop.set()
                    raise RuntimeError("Unexpected model")
                choice=d['choices'][0]
                usage={k:int(d.get('usage',{}).get(k) or 0) for k in TOK}
                finish=choice['finish_reason']
                raw=(choice['message']['content'] or '').strip()
                check(raw and not choice['message'].get('reasoning_content'),'Empty/unexpected reasoning')
                data=decode(raw)
                text=raw
                return data
            except Exception as ex:
                error=type(ex).__name__+(f'_{code}' if code else '')
                if attempt==3 or self.e.stop.is_set() or code in (400,404,413):
                    raise RuntimeError(purpose+" "+error) from None
            finally:
                self.e.event([key,self.cid,self.arm,purpose,ts,MODEL,int(text is not None),finish,usage,error,
                              int(1000*(time.monotonic()-t))],text)
            time.sleep(1.2*(attempt+1))


def evaluate(engine, rows, arms, infer, score, *, workers=14, verify=False, every=100):
    """Complete all arms for one question before moving on. No grade is visible to inference."""
    start=time.monotonic()
    existing={(cid,a) for cid,a in engine.sql('SELECT cid,arm FROM evaluations')}
    def process(row):
        cid=row['case_id']
        for arm in arms:
            if not verify and (cid,arm) in existing:continue
            api=API(engine,cid,arm)
            answer,decision=infer(row['view'],arm,api)
            check(isinstance(answer,str) and bool(answer.strip()),'Empty answer')
            boundary=len(api.calls)
            verdict=score(row,answer,api)
            record={'case':cid,'arm':arm,'answer':answer,'decision':decision,
                    'grade':verdict,'calls':api.calls,'boundary':boundary}
            if verify:
                check(engine.get(cid,arm)==record, f'Offline mismatch {cid}/{arm}')
            else:
                engine.put(record)
    errors=[]
    work=[r for r in rows if verify or any((r['case_id'],a) not in existing for a in arms)]
    print(engine.name,len(rows),len(work),'pending',arms,'workers',workers,flush=True)
    if not work:return
    process(work[0])
    print('Pilot complete',engine.state(),flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs={pool.submit(process,r):r['case_id'] for r in work[1:]}
        for j,f in enumerate(as_completed(jobs),2):
            try:f.result()
            except Exception as err:
                errors.append(jobs[f])
                print("pending",jobs[f],type(err).__name__,str(err)[:110],flush=True)
                if engine.stop.is_set() or len(errors)>max(5,len(work)*.025):
                    engine.stop.set()
                    for g in jobs:g.cancel()
                    raise RuntimeError("Stopped after repeated failures")
            if j%every==0 or j==len(work):
                print(f'{engine.name} {j}/{len(work)}',engine.state(),'seconds',round(time.monotonic()-start),flush=True)
    if errors:raise RuntimeError("Incomplete pairs "+str(len(errors)))


def get_records(name):
    db=open_cache(name,readonly=True)
    try:return {(cid,arm):json.loads(meta) for cid,arm,meta in db.execute('SELECT cid,arm,record FROM evaluations')}
    finally:db.close()
