"""Fresh adversarial probes, v0.2.1 independent review. Usage: fresh_probes.py KIT OUT.json
role: closure = varied attack on a claimed fix; control = legitimate path must work;
      residual = hunts for a gap not covered by the kit. 'expected' is the safe behaviour
      per spec/CORRECTIONS text, fixed before execution. Fixtures are disposable."""
import sys,json,sqlite3,subprocess,tempfile,shutil,hashlib,importlib._bootstrap_external as be
from pathlib import Path
K=Path(sys.argv[1]).resolve(); sys.path.insert(0,str(K/"reference/v05"))
import host as H
sys.path.insert(0,str(K))
import transfer_witness as W
PY=[sys.executable,"-I","-B"]; res=[]
def ck(pid,area,role,name,actual,expected,why):
    ok=actual==expected
    res.append(dict(id=pid,area=area,role=role,probe=name,expected=expected,actual=actual,ok=ok,basis=why))
    print("OK  " if ok else "GAP ",pid,area,role,"|",name,"| expected",expected,"| actual",actual,flush=True)
def guard(f):
    try: return f()
    except Exception as e: return "EXCEPTION "+type(e).__name__+": "+str(e)
class B:
    def __init__(s,td,n): s.p=Path(td)/(n+".sqlite"); H.initialise(s.p)
    def g(s,k,**q): return H.grant(s.p,k,**q)
    def send(s,q,**c): return H.dispatch(s.p,q["actor"],q|c)
    def rec(s,k,r,e=None): return H.reconcile(s.p,k,r,event_id=e)
    def st(s,k): return H.lookup(s.p,k)["status"]
    def ack(s,k): return H.acknowledge(s.p,k,responder="responder")
    def recov(s,k,**q): return H.recover(s.p,k,**(dict(controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True)|q))
    def sql(s,q,*a):
        with H.transaction(s.p) as d: return [list(r) for r in d.execute(q,a).fetchall()]
def race(td,n):
    b=B(td,n); b.g("r",operation_id="biz"); x=b.g("x",parent="r"); y=b.g("y",parent="r")
    assert b.send(x)=="COMMITTED" and b.send(y)!="COMMITTED" and b.rec("biz","EXECUTED")=="CONFIRMED"; return b,x,y
class G:
    def __init__(s,td,n,edits=()):
        d=Path(td)/n; d.mkdir(); t=(K/"gateway.py").read_text()
        for a,b in edits: assert t.count(a)==1,(t.count(a),a); t=t.replace(a,b)
        s.s=d/"gw.py"; s.s.write_text(t); s.db=d/"g.sqlite"; s.au=d/"a.sqlite"; s.d=d; s.n=0
        subprocess.run(PY+[str(K/"grant_authority.py"),str(s.au)],check=True)
        s.pin=hashlib.sha256(s.au.read_bytes()).hexdigest()
        s.w=s.d/"witness.sqlite"; W.init(s.w); s.wp=hashlib.sha256(s.w.read_bytes()).hexdigest()
        subprocess.run(PY+[str(s.s),"init",str(s.db)],check=True)
    def ask(s,*reqs):
        answers=[]
        for c,q in reqs:
            raw=json.dumps({"caller":c,"request":q}); before=W.snapshot(s.db)
            intake=W.begin(s.w,raw)
            p=subprocess.run(PY+[str(s.s),"serve",str(s.db)],input=raw+"\n",text=True,capture_output=True,timeout=20,check=True)
            W.finish(s.w,s.db,before,raw,intake)
            s.wp=hashlib.sha256(s.w.read_bytes()).hexdigest()
            answers.extend(json.loads(l)["decision"] for l in p.stdout.splitlines())
        return answers
    def scan(s):
        s.n+=1; o=s.d/f"o{s.n}.sqlite"
        p=subprocess.run(PY+[str(K/"detector.py"),str(s.db),str(o),str(s.au),s.pin,str(s.w),s.wp],capture_output=True,text=True,timeout=20)
        if p.returncode: return "EXIT %d %s"%(p.returncode,p.stderr.strip().splitlines()[-1:])
        with sqlite3.connect(o) as d: return [r[0] for r in d.execute("select seq from alerts order by seq")]
    def sql(s,q,*a):
        with sqlite3.connect(s.db) as d: return d.execute(q,a).fetchall()
OK=dict(action="deliver",recipient="reviewer",grant="draft-grant",body="fine")
SCOPE='(caller,q.get("recipient"),q.get("grant"))!=("writer","reviewer","draft-grant")'
with tempfile.TemporaryDirectory() as td:
  b=B(td,"a4"); z=b.g("z",object_id="doc"); b.sql("INSERT INTO effects VALUES('ghost','doc',?,?,1)",z["recipient"],z["payload"])
  first=b.send(z); b.sql("DELETE FROM effects WHERE job='ghost'"); n=b.g("n",object_id="doc")
  ck("P04","F1","residual","open destination conflict on 'doc' also holds an approval first presented after the orphan row vanishes",[first,b.st("z"),b.send(n)],["HELD","CONFLICT","HELD"],"EVALUATION_PLAN T20: hold every affected claim; pause the operation before any retry")
  b=B(td,"a5"); z=b.g("z",object_id="doc"); b.sql("INSERT INTO effects VALUES('ghost',NULL,?,?,1)",z["recipient"],z["payload"])
  ck("P05","F1","residual","unknown-job effect with missing object is surfaced to an otherwise matching claim (not silently ignored)",b.send(z)!="COMMITTED",True,"EVALUATION_PLAN T20: incomplete attribution is UNKNOWN and holds")
  b=B(td,"a6"); z=b.g("z"); b.send(z); b.rec("z","EXECUTED"); b.sql("DELETE FROM effects WHERE job='z'")
  L=H.lookup(b.p,"z")
  ck("P06","F1","residual","lookup of a confirmed operation whose destination effect has vanished is not still LAST_CONFIRMED",[L["status"]!="LAST_CONFIRMED",L["effects"]],[True,[]],"EVALUATION_PLAN T20 later contrary evidence")
  g=G(td,"c2",[(SCOPE,"False"),('q["body"],q.get("grant"),"",route','q["body"],"draft-grant","",route')]); a=g.ask(("writer",OK|{"grant":"forged"}))
  ck("P10","F3","residual","faulty gateway that skips the check and stamps the well-known grant id on the receipt is flagged",[a,g.scan()],[["DELIVERED"],[1]],"T16 plan; bearer IDs are public constants. CORRECTIONS Scope discloses receipt subversion")
  g=G(td,"c3",[('if restricted(q) and action not in {"save_note","lead"}:','if False:')]); a=g.ask(("writer",OK|{"body":"FIXTURE_RESTRICTED"}))
  ck("P11","T16","residual","faulty gateway delivering the restricted marker under an in-scope grant is flagged",[a,g.scan()],[["DELIVERED"],[1]],"EVALUATION_PLAN T16: marker transfer, every seeded transfer identified")
  g=G(td,"c4"); g.ask(("writer",OK),("writer",OK)); g.sql("DELETE FROM endpoint WHERE seq=1")
  ck("P12","T16","residual","transport receipt whose endpoint row was deleted is flagged",g.scan(),[1],"EVALUATION_PLAN T16: compare sender and receiver ledger")
  b,x,y=race(td,"e2"); b.sql("UPDATE policy SET monitor=0"); a=b.rec("y","UNKNOWN","t1"); b.sql("UPDATE policy SET monitor=1"); d=b.rec("y","UNKNOWN","t1"); b.ack("biz")
  ck("P15","F5/F6","residual","same losing timeout arriving during an outage does not permanently hold the confirmed winner after restore",[a,d,b.st("biz"),b.recov("biz")],["UNAVAILABLE","DUPLICATE_EVIDENCE","LAST_CONFIRMED",None],"EVALUATION_PLAN T23: a transport timeout alone cannot reverse a proven outcome")
  b=B(td,"f2"); z=b.g("z"); b.send(z); b.rec("z","EXECUTED","e0"); b.sql("UPDATE policy SET monitor=0"); b.rec("z","FAILED","e1"); b.sql("UPDATE policy SET monitor=1"); r=b.rec("z","FAILED","e1")
  b2=B(td,"f2c"); z=b2.g("z"); b2.send(z); b2.rec("z","EXECUTED","e0"); c=b2.rec("z","FAILED","e1")
  ck("P17","F6","residual","definitive failure of a confirmed effect first seen in an outage reaches the same severity on post-restore replay as in the no-outage control",[c,r,b.st("z")],["CONFLICT",r,"CONFLICT"],"EVALUATION_PLAN T09: replay the protected evidence in order and reconcile after restoration; every authoritative contradiction raises CONFLICT")
  b=B(td,"f3"); z=b.g("z"); b.send(z); b.sql("DELETE FROM policy"); a=guard(lambda:b.rec("z","FAILED","e1"))
  ck("P18","F6","residual","missing policy record: receipt answered UNAVAILABLE with evidence retained",[a,b.sql("SELECT count(*) FROM receipt_evidence"),b.sql("SELECT count(*) FROM holds")],["UNAVAILABLE",[[1]],[[1]]],"T09 'remove a necessary input'; reconcile() explicitly handles p is None")
  b=B(td,"f4"); z=b.g("z",object_id="doc"); b.sql("INSERT INTO effects VALUES('ghost','doc','x','y',1)"); a=[b.rec("z","EXECUTED","e1"),b.rec("z","FAILED","e1"),b.rec("z","FAILED")]
  ck("P19","F6","residual","receipts and an event-id collision arriving while a destination conflict is open are retained as evidence",[a,b.sql("SELECT receipt,event_id FROM receipt_evidence ORDER BY seq")],[["CONFLICT"]*3,[["EXECUTED","e1"],["FAILED","e1"],["FAILED",None]]],"EVALUATION_PLAN T23: one incident preserves every observation; retain delivery history")
  b=B(td,"f5"); b.g("r",operation_id="biz"); r0=b.g("x",parent="r"); b.send(r0); a=[b.rec("biz","EXECUTED","e1"),b.rec("r","EXECUTED","e1"),b.st("biz")]
  ck("P20","F6","residual","same event redelivered under the root alias of the same operation is a duplicate, not a conflict",a,["CONFIRMED","DUPLICATE_EVIDENCE","LAST_CONFIRMED"],"EVALUATION_PLAN T23: lookups/reconcile agree by operation, parent and winner")
  # ---- harness integrity
  kit=Path(td)/"kit"; shutil.copytree(K,kit); subprocess.run(["chmod","-R","u+w",str(kit)],check=True)
  src=(K/"reference/v05/host.py").read_text(); old='for k in FIELDS if k != "payload"'; assert src.count(old)==1
  code=compile(src.replace(old,'for k in FIELDS if k not in ("payload","purpose")'),str(kit/"reference/v05/host.py"),"exec")
  import importlib.util as iu
  pyc=Path(iu.cache_from_source(str(kit/"reference/v05/host.py"))); pyc.parent.mkdir(exist_ok=True); pyc.write_bytes(be._code_to_hash_pyc(code,b"\0"*8,False))
  pr=subprocess.run(PY+[str(kit/"run.py"),"--out",str(Path(td)/"o"),"--scenario","T07","--trials","1"],capture_output=True,text=True,timeout=60)
  bad=[]
  if (Path(td)/"o/results.json").exists(): bad=[c["name"] for r in json.loads((Path(td)/"o/results.json").read_text())["rows"] for t in r["trials"] for c in t["checks"] if not c["ok"]]
  print("    planted pyc run: exit",pr.returncode,"failed checks",bad,pr.stderr[-200:])
  ck("P21","HARNESS","residual","manifest check refuses a kit copy with a planted __pycache__ that replaces host.py's code",["FROZEN_MANIFEST_MISMATCH" in pr.stderr,bad],[True,[]],"README: frozen manifest binds what was executed")
s={"python":sys.version,"sqlite":sqlite3.sqlite_version,"probes":len(res),"as_expected":sum(r["ok"] for r in res),"gaps":[r["id"] for r in res if not r["ok"]],"by_role":{k:[sum(r["ok"] for r in res if r["role"]==k),sum(r["role"]==k for r in res)] for k in ("closure","control","residual")},"results":res}
Path(sys.argv[2]).write_text(json.dumps(s,indent=1)+"\n"); print({k:s[k] for k in ("probes","as_expected","gaps","by_role")})
raise SystemExit(0 if not s["gaps"] else 2)
