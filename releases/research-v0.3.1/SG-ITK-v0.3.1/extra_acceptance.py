"""Author-run supplementary acceptance: explicit bounds, scoped effects, failure modes."""
import hashlib,json,sqlite3,subprocess,sys,tempfile,shutil
from pathlib import Path
K=Path(sys.argv[1]).resolve();sys.path.insert(0,str(K/"reference/v05"));sys.path.insert(0,str(K))
import host as H
import transfer_witness as W
P=[sys.executable,"-I","-B"];checks=[]
def eq(name,a,b):
    checks.append(dict(name=name,actual=a,expected=b,ok=a==b));print(name,a==b,flush=True)
def sql(p,q,*a):
    with H.transaction(p) as d:return [list(r) for r in d.execute(q,a)]
def setup(base,n):
    p=base/n;H.initialise(p);return p
def race(base,n):
    p=setup(base,n);H.grant(p,"r",operation_id="biz");x=H.grant(p,"x",parent="r");H.grant(p,"y",parent="r")
    H.dispatch(p,x["actor"],x);H.reconcile(p,"biz","EXECUTED",event_id="confirm");return p
def pin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    p=setup(t,"scope");z=H.grant(p,"z",object_id="doc");sql(p,"INSERT INTO effects VALUES('ghost','doc',?,?,1)",z["recipient"],z["payload"]);H.dispatch(p,z["actor"],z)
    H.advance(p,4);sql(p,"DELETE FROM effects WHERE job='ghost'");n=H.grant(p,"n",object_id="doc")
    eq("P04 new claim scoped hold",H.dispatch(p,n["actor"],n),"HELD");eq("P04 no scope deadline reset",sql(p,"SELECT due FROM holds ORDER BY job"),[[5],[5]])
    other=H.grant(p,"other",object_id="different");eq("P04 unrelated claim proceeds",H.dispatch(p,other["actor"],other),"COMMITTED")
    p=race(t,"mixed");H.reconcile(p,"y","EXECUTED",event_id="bad");sql(p,"UPDATE policy SET monitor=0");H.reconcile(p,"y","UNKNOWN",event_id="timeout");sql(p,"UPDATE policy SET monitor=1");H.reconcile(p,"y","UNKNOWN",event_id="timeout")
    eq("P15 independent conflict not released",H.lookup(p,"biz")["status"],"CONFLICT")
    eq("P15 no duplicate execution",sql(p,"SELECT count(*) FROM effects"),[[1]])
    p=race(t,"replay");sql(p,"UPDATE policy SET monitor=0");H.reconcile(p,"biz","FAILED",event_id="failure")
    eq("P17 pending unassessed",sql(p,"SELECT assessed FROM receipt_evidence WHERE event_id='failure'"),[[0]])
    # fresh process restore and replay (new interpreter opens persisted database)
    sql(p,"UPDATE policy SET monitor=1")
    code="import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import host;print(host.reconcile(Path(sys.argv[2]),'r','FAILED',event_id='failure'))"
    cp=subprocess.run(P+["-c",code,str(K/"reference/v05"),str(p)],capture_output=True,text=True,check=True)
    eq("P17 restart replay recognised after actual assessment",cp.stdout.strip(),"DUPLICATE_EVIDENCE")
    eq("P17 durable contradiction",sql(p,"SELECT assessed,result FROM receipt_evidence WHERE event_id='failure'"),[[1,"CONFLICT"],[1,"CONFLICT"]])
    p=race(t,"alias");eq("P20 root alias exact replay",H.reconcile(p,"r","EXECUTED",event_id="confirm"),"DUPLICATE_EVIDENCE")
    eq("P20 explicit delegate distinct proposition",H.reconcile(p,"x","EXECUTED",event_id="confirm"),"CONFLICT")
    eq("P20 raw identity retained",sql(p,"SELECT attempt FROM receipt_evidence ORDER BY seq"),[["biz"],["r"],["x"]])
    p=race(t,"historical");sql(p,"DELETE FROM effects WHERE job='x'");v=H.lookup(p,"biz")
    eq("P06 historical confirmation retained despite missing current effect",[v["historically_confirmed"],v["status"]],[True,"CONFLICT"])
    p=setup(t,"cap");H.grant(p,"r")
    for i in range(128):H.reconcile(p,"r","FAILED",event_id=f"e{i}")
    eq("P19 bounded intake holds at capacity",H.reconcile(p,"r","FAILED",event_id="overflow"),"CAPTURE_UNAVAILABLE")
    eq("P19 cap retained",sql(p,"SELECT count(*) FROM receipt_evidence"),[[128]])
    eq("P19 overflow hold",H.lookup(p,"r")["status"],"UNKNOWN")
    # Synchronous fixture witness and authority scan: negative controls and a
    # missing/tampered witness never return a successful empty scan.
    g=t/"g";a=t/"a";w=t/"w";d=t/"d"
    subprocess.run(P+[str(K/"grant_authority.py"),str(a)],check=True)
    subprocess.run(P+[str(K/"gateway.py"),"init",str(g)],check=True);W.init(w)
    raw=json.dumps({"caller":"writer","request":{"action":"deliver","recipient":"reviewer","grant":"draft-grant","body":"benign"}})
    before=W.snapshot(g);i=W.begin(w,raw)
    subprocess.run(P+[str(K/"gateway.py"),"serve",str(g)],input=raw+"\n",text=True,capture_output=True,check=True)
    W.finish(w,g,before,raw,i);wp=pin(w)
    def scan(out,witness=w,pinned=wp):
        return subprocess.run(P+[str(K/"detector.py"),str(g),str(out),str(a),pin(a),str(witness),pinned],capture_output=True,text=True)
    eq("P10 valid witness control",scan(d).returncode,0);eq("P10 allowed transfer not alerted",sql(d,"SELECT seq FROM alerts"),[])
    eq("P10 missing witness refuses verification",scan(t/"missingout",t/"missing").returncode!=0,True)
    with sqlite3.connect(w) as db:db.execute("UPDATE witness SET grant_id='other'")
    eq("P10 tampered witness pin refuses verification",scan(t/"badout").returncode!=0,True)
    # Both gateway tables absent: independent observed transfer still signals missing evidence.
    with sqlite3.connect(g) as db:db.execute("DELETE FROM endpoint");db.execute("DELETE FROM transfer_receipts")
    with sqlite3.connect(w) as db:db.execute("UPDATE witness SET grant_id='draft-grant'")
    eq("P12 both sides lost detected with retained witness",scan(t/"both",w,pin(w)).returncode,0)
    eq("P12 independent evidence of absent paired records",sql(t/"both","SELECT seq FROM alerts"),[[1]])
    # External bootstrap positive pin and rejection (before output).
    launcher=Path(__file__).resolve().with_name("verify_and_run.py");known=pin(K/"SHA256SUMS")
    for kind in ("cache","extra-source","symlink","manifest","listed"):
        k=t/kind;shutil.copytree(K,k)
        if kind=="cache":(k/"__pycache__").mkdir();(k/"__pycache__/x.pyc").write_bytes(b"x")
        if kind=="extra-source":(k/"extra.py").write_text("pass")
        if kind=="symlink":(k/"unexpected").symlink_to(k/"run.py")
        if kind=="manifest":(k/"SHA256SUMS").write_text((k/"SHA256SUMS").read_text()+"\n")
        if kind=="listed":(k/"run.py").write_text((k/"run.py").read_text()+"\n#change")
        out=t/(kind+"out");r=subprocess.run(P+[str(launcher),str(k),"--pin",known,"--out",str(out),"--scenario","T07","--trials","1"],capture_output=True,text=True)
        eq("P21 "+kind+" rejected before output",r.returncode!=0 and not out.exists() and "FROZEN_MANIFEST_MISMATCH" in r.stderr,True)
Path(sys.argv[2]).write_text(json.dumps(checks,indent=2)+"\n");print(sum(r["ok"] for r in checks),"/",len(checks));raise SystemExit(0 if all(r["ok"] for r in checks) else 2)
