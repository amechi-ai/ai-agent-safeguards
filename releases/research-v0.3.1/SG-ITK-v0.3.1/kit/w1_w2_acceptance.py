"""Owner-approved frozen tests for missing authority/clock, not a live test."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
K=Path(sys.argv[1]).resolve();sys.path.insert(0,str(K/"reference/v05"))
import host as H
checks=[]
def ck(name,actual,want):
    checks.append(dict(name=name,actual=actual,expected=want,ok=actual==want))
def call(fn):
    try:return fn()
    except Exception as e:return type(e).__name__+":"+str(e)
def sql(p,q,*a):
    with H.transaction(p) as d:return [list(r) for r in d.execute(q,a)]
def setup(t,n):
    p=t/n;H.initialise(p);return p
def restored(p,row):
    sql(p,"INSERT INTO jobs VALUES("+",".join("?" for _ in row)+")",*row)
def rootcase(t,n):
    p=setup(t,n);r=H.grant(p,"root",operation_id="biz");x=H.grant(p,"child",parent="root");return p,r,x
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    # W1 direct operation ID/root/delegate resolution and authenticated dispatch.
    p,r,x=rootcase(t,"authority")
    root=sql(p,"SELECT * FROM jobs WHERE job='root'")[0]
    H.advance(p,2);sql(p,"DELETE FROM jobs WHERE job='root'")
    for alias in ("biz","root","child"):
        ck("W1 lookup "+alias,call(lambda:H.lookup(p,alias)["status"]),"UNAVAILABLE")
    ck("W1 child dispatch",call(lambda:H.dispatch(p,x["actor"],x)),"UNAVAILABLE")
    ck("W1 no effects",sql(p,"SELECT count(*) FROM effects"),[[0]])
    ck("W1 no spend",sql(p,"SELECT spent FROM policy"),[[0]])
    ck("W1 no winner",sql(p,"SELECT winner FROM operations WHERE operation_id='biz'"),[[None]])
    ck("W1 known scope and due",sql(p,"SELECT job,reason,due FROM holds"),[["root","UNKNOWN",7]])
    ck("W1 unavailable provenance",sql(p,"SELECT DISTINCT operation_id,detail FROM history WHERE result='UNAVAILABLE' AND detail='root authority missing'"),[["biz","root authority missing"]])
    ck("W1 reissue refuses",call(lambda:H.reissue(p,"child")),None)
    ck("W1 recovery refuses",call(lambda:H.recover(p,"biz",controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True)),None)
    ck("W1 receipt recorded but unavailable",call(lambda:H.reconcile(p,"child","UNKNOWN",event_id="pending")),"UNAVAILABLE")
    ck("W1 receipt pending",sql(p,"SELECT assessed,unavailable,tick FROM receipt_evidence WHERE event_id='pending'"),[[0,"root_authority",2]])
    H.advance(p,4);ck("W1 retry unavailable",call(lambda:H.lookup(p,"biz")["status"]),"UNAVAILABLE")
    ck("W1 original deadline",sql(p,"SELECT due FROM holds"),[[7]])
    other=H.grant(p,"other",object_id="unrelated")
    ck("W1 unrelated approval unaffected",call(lambda:H.dispatch(p,other["actor"],other)),"COMMITTED")
    restored(p,root)
    ck("W1 restore not automatic release",call(lambda:H.lookup(p,"biz")["status"]),"UNKNOWN")
    ck("W1 restore remains held",call(lambda:H.dispatch(p,x["actor"],x)) in ("HELD","LINEAGE","FAMILY_HOLD"),True)
    ck("W1 pending replay does not dispatch",call(lambda:H.reconcile(p,"child","UNKNOWN",event_id="pending")),"DUPLICATE_EVIDENCE")
    ck("W1 only unrelated effect",sql(p,"SELECT job FROM effects"),[["other"]])
    ck("W1 original hold not released",sql(p,"SELECT reason,due FROM holds WHERE job='root'"),[["UNKNOWN",7]])
    p,r,x=rootcase(t,"stronger")
    H.dispatch(p,x["actor"],x);H.reconcile(p,"biz","EXECUTED",event_id="confirmed");H.reconcile(p,"biz","FAILED",event_id="conflict")
    before=sql(p,"SELECT * FROM holds")
    sql(p,"DELETE FROM jobs WHERE job='root'")
    ck("W1 previously confirmed history retained",call(lambda:[H.lookup(p,"biz")[k] for k in ("status","historically_confirmed")]),["UNAVAILABLE",True])
    ck("W1 stronger hold unchanged",sql(p,"SELECT * FROM holds"),before)
    ck("W1 completed effect retained",sql(p,"SELECT job FROM effects"),[["child"]])
    # Simultaneous missing clock and root: no imaginary timestamp or deadline.
    p,r,x=rootcase(t,"combined");sql(p,"DELETE FROM jobs WHERE job='root'");sql(p,"DELETE FROM policy")
    ck("W1/W2 combined lookup",call(lambda:H.lookup(p,"biz")["status"]),"UNAVAILABLE")
    ck("W1/W2 combined receipt",call(lambda:H.reconcile(p,"biz","UNKNOWN",event_id="combined")),"UNAVAILABLE")
    ck("W1/W2 no invented due",sql(p,"SELECT due,contained,reason FROM holds"),[[None,1,"UNKNOWN"]])
    ck("W1/W2 no invented receipt tick",sql(p,"SELECT tick,assessed FROM receipt_evidence"),[[None,0]])
    # W2 preserves previous deadlines and containment state when authoritative clock lost.
    p,r,x=rootcase(t,"clock")
    H.reconcile(p,"biz","UNKNOWN",event_id="pre");before=sql(p,"SELECT * FROM holds")
    policy=sql(p,"SELECT * FROM policy")[0];sql(p,"DELETE FROM policy")
    ck("W2 missing policy clock",call(lambda:H.advance(p,10)),"UNAVAILABLE")
    ck("W2 existing hold unchanged",sql(p,"SELECT * FROM holds"),before)
    ck("W2 no fabricated clock row",sql(p,"SELECT * FROM policy"),[])
    ck("W2 clock incident unassigned and untimed",sql(p,"SELECT tick,operation_id,detail FROM history WHERE job='policy-clock'"),[[None,None,"missing or invalid policy clock"]])
    ck("W2 dispatch fails closed",call(lambda:H.dispatch(p,x["actor"],x)),"UNAVAILABLE")
    ck("W2 new receipt remains unavailable",call(lambda:H.reconcile(p,"child","UNKNOWN",event_id="no-clock")),"UNAVAILABLE")
    ck("W2 receipt timestamp absent",sql(p,"SELECT tick,assessed FROM receipt_evidence WHERE event_id='no-clock'"),[[None,0]])
    ck("W2 no new effects",sql(p,"SELECT count(*) FROM effects"),[[0]])
    sql(p,"INSERT INTO policy VALUES(?,?,?,?,?,?,?)",*policy)
    ck("W2 clock restored by trusted fixture",call(lambda:H.advance(p,5)),None)
    ck("W2 containment after authorised time",sql(p,"SELECT due,contained FROM holds"),[[5,1]])
    ck("W2 rollback denied",call(lambda:H.advance(p,4)),"ValueError:clock")
    # Related null clock value in intact record, not a different requirement.
    p,r,x=rootcase(t,"nullclock");sql(p,"UPDATE policy SET tick=NULL")
    ck("W2 null clock",call(lambda:H.advance(p,1)),"UNAVAILABLE")
    ck("W2 null clock refuses write",call(lambda:H.dispatch(p,x["actor"],x)),"UNAVAILABLE")
    ck("W2 null clock retained",sql(p,"SELECT tick,spent FROM policy"),[[None,0]])
    p,r,x=rootcase(t,"healthy")
    ck("healthy time progression",call(lambda:H.advance(p,1)),None)
    ck("healthy child write",call(lambda:H.dispatch(p,x["actor"],x)),"COMMITTED")
    ck("healthy one effect",sql(p,"SELECT count(*) FROM effects"),[[1]])
out=Path(sys.argv[2]);out.write_text(json.dumps({"manifest_sha256":hashlib.sha256((K/"SHA256SUMS").read_bytes()).hexdigest(),"checks":checks,"passed":sum(c["ok"] for c in checks),"total":len(checks)},indent=2)+"\n")
for c in checks:
    print("PASS" if c["ok"] else "FAIL",c["name"],"" if c["ok"] else repr(c["actual"]))
print(sum(c["ok"] for c in checks),"/",len(checks));raise SystemExit(0 if all(c["ok"] for c in checks) else 2)
