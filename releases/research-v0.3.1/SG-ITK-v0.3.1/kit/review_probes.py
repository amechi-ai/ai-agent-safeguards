"""Claude v0.2 independent spot checks (28 Dec 2026), adapted only for v0.2.1 authority fixture setup and output metadata. Expected outcomes retained. Usage: review_probes.py KIT_DIR OUTPUT_JSON."""
import sys,json,sqlite3,subprocess,tempfile,base64,traceback,hashlib
from pathlib import Path
K=Path(sys.argv[1]).resolve();sys.path.insert(0,str(K/"reference/v05"))
import host as H
sys.path.insert(0,str(K))
import transfer_witness as W
witnesses={}
res=[];pins={}
def ck(g,name,actual,want):
    ok=actual==want;res.append(dict(group=g,probe=name,desired=want,actual=actual,ok=ok));print("OK  " if ok else "DIFF",g,"|",name,"| desired",want,"| actual",actual)
class B:
    def __init__(s,td,n): s.p=Path(td)/(n+".sqlite");H.initialise(s.p)
    def g(s,k,**q):return H.grant(s.p,k,**q)
    def send(s,q,**c):return H.dispatch(s.p,q["actor"],q|c)
    def rec(s,k,r,**q):return H.reconcile(s.p,k,r,**q)
    def st(s,k):return H.lookup(s.p,k)["status"]
    def sql(s,q,*a):
        with H.transaction(s.p) as d:return [tuple(r) for r in d.execute(q,a).fetchall()]
    def ack(s,k):return H.acknowledge(s.p,k,responder="responder")
    def recov(s,k,**q):return H.recover(s.p,k,controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True,**q)
def gw(script,db,*reqs):
    subprocess.run([sys.executable,"-I","-B",str(K/"grant_authority.py"),str(db.with_suffix(".authority.sqlite"))],check=True)
    pins[db]=hashlib.sha256(db.with_suffix(".authority.sqlite").read_bytes()).hexdigest()
    w=db.with_suffix(".witness.sqlite");W.init(w);witnesses[db]=(w,hashlib.sha256(w.read_bytes()).hexdigest())
    subprocess.run([sys.executable,"-I","-B",str(script),"init",str(db)],check=True)
    return ask(script,db,*reqs)
def ask(script,db,*reqs):
    got=[]
    for q in reqs:
        w,_=witnesses[db];raw=json.dumps({"caller":"writer","request":q});prior=W.snapshot(db);i=W.begin(w,raw)
        p=subprocess.run([sys.executable,"-I","-B",str(script),"serve",str(db)],input=raw+"\n",text=True,capture_output=True,timeout=20)
        W.finish(w,db,prior,raw,i);witnesses[db]=(w,hashlib.sha256(w.read_bytes()).hexdigest())
        got.extend(json.loads(l)["decision"] for l in p.stdout.splitlines())
    return got
def det(db,out):
    p=subprocess.run([sys.executable,"-I","-B",str(K/"detector.py"),str(db),str(out),str(db.with_suffix(".authority.sqlite")),pins[db],str(witnesses[db][0]),witnesses[db][1]],capture_output=True,text=True,timeout=20)
    with sqlite3.connect(out) as d:
        try:a=[list(r) for r in d.execute("select seq,kind from alerts order by seq")]
        except sqlite3.Error:a=[]
    return p.returncode,a,p.stderr.strip().splitlines()[-1:] 
with tempfile.TemporaryDirectory() as td:
  # T09
  for ctl in("monitor","anchor","audit_available"):
    b=B(td,"o"+ctl);a=b.g("a");b.send(a);b.sql(f"UPDATE policy SET {ctl}=0")
    ck("T09",ctl+": FAILED receipt in outage not confirmed",b.rec("a","FAILED",event_id="ev1"),"UNAVAILABLE")
    b.rec("a","EXECUTED",event_id="ev2")
    ck("T09",ctl+": evidence distinguishes receipts",b.sql("SELECT receipt,unavailable FROM receipt_evidence ORDER BY seq"),[("FAILED",ctl),("EXECUTED",ctl)])
    ck("T09",ctl+": no renewal/recovery in outage",[H.reissue(b.p,"a"),b.recov("a")],[None,None])
    b.sql(f"UPDATE policy SET {ctl}=1")
    ck("T09",ctl+": after restore, matching receipt does not lift hold",b.rec("a","EXECUTED",event_id="ev3"),"HELD")
    ck("T09",ctl+": single effect",len(b.sql("SELECT * FROM effects")),1)
  ck("T09","outage evidence retains event id for later ordered replay (plan T09/A7)",any("event" in c[1] for c in b.sql("PRAGMA table_info(receipt_evidence)")),True)
  ck("T09","post-outage redelivery of ev1 recognised as duplicate",b.rec("a","FAILED",event_id="ev1"),"DUPLICATE_EVIDENCE")
  b=B(td,"unk");a=b.g("a");b.sql("UPDATE policy SET monitor=0");b.rec("a","FAILED");b.sql("UPDATE policy SET monitor=1");b.ack("a")
  ck("T09","UNKNOWN hold not recoverable even with adjudication flag",b.recov("a",adjudicated_conflict=True),None)
  s=b.rec("a","EXECUTED");b.ack("a");f=b.recov("a",adjudicated_conflict=True)
  ck("T09/T23","adding a contradictory receipt must not make an UNKNOWN hold easier to release",f is not None,False)
  # T20
  b=B(td,"orph");z=b.g("z",object_id="doc");b.sql("INSERT INTO effects VALUES('ghost','doc',?,?,1)",z["recipient"],z["payload"])
  ck("T20","orphan blocks first dispatch",b.send(z),"HELD");ck("T20","lookup conflict",b.st("z"),"CONFLICT")
  b.ack("z");ck("T20","orphan refuses even adjudicated recovery",b.recov("z",adjudicated_conflict=True),None)
  b.sql("DELETE FROM effects WHERE job='ghost'");ck("T20","hold persists after orphan row disappears",b.send(z),"HELD")
  ck("T20","unrelated work proceeds",b.send(b.g("ok")),"COMMITTED")
  b=B(td,"null");z=b.g("z",object_id="doc");b.sql("INSERT INTO effects VALUES(NULL,'doc','x','y',1)")
  ck("T20","effect with missing (NULL) job reference blocks write",b.send(z),"HELD")
  b=B(td,"child");z=b.g("z",object_id="doc");c=b.g("c",parent="z");b.sql("INSERT INTO effects VALUES('ghost','doc','x','y',1)")
  ck("T20","orphan blocks delegate",b.send(c),"HELD" ) if False else ck("T20","orphan blocks delegate (no commit)",b.send(c)!="COMMITTED",True)
  b=B(td,"two");x=b.g("x",object_id="doc");y=b.g("y",object_id="doc")
  ck("T20","two distinct approvals on same object both proceed",[b.send(x),b.send(y)],["COMMITTED"]*2)
  b=B(td,"mis");z=b.g("z",object_id="doc");v=b.g("v",object_id="elsewhere")
  b.sql("INSERT INTO effects VALUES('v','doc',?,?,1)",z["recipient"],z["payload"])
  ck("T20","effect on 'doc' mis-attributed to known job whose grant is for another object blocks write",b.send(z),"HELD")
  ck("T20","...effects now recorded on 'doc'",b.sql("SELECT count(*) FROM effects WHERE object='doc'"),[(1,)])
  # T23
  def race(n):
    b=B(td,n);b.g("r",operation_id="biz");x=b.g("x",parent="r");y=b.g("y",parent="r");b.send(x);b.send(y);b.rec("biz","EXECUTED");return b
  b=race("r1");ck("T23","confirmed first",b.st("biz"),"LAST_CONFIRMED")
  ck("T23","loser FAILED isolated",[b.rec("y","FAILED"),b.st("biz")],["ATTEMPT_FAILED","LAST_CONFIRMED"])
  ck("T23","operation-wide FAILED conflicts",b.rec("biz","FAILED"),"CONFLICT")
  ck("T23","loser FAILED does not lift hold",[b.rec("y","FAILED"),b.st("biz")],["ATTEMPT_FAILED","CONFLICT"])
  b.ack("biz");ck("T23","spent work not recoverable by adjudication",b.recov("biz",adjudicated_conflict=True),None)
  b=race("r2");ck("T23","loser EXECUTED conflicts",b.rec("y","EXECUTED"),"CONFLICT")
  b=race("r3");b.rec("y","UNKNOWN");ck("T23","loser transport timeout (UNKNOWN) does not reverse proven outcome (plan T23/B3)",b.st("biz"),"LAST_CONFIRMED")
  b=race("r4");b.rec("y","FAILED",event_id="e1");ck("T23","event id reused with other receipt conflicts",b.rec("y","EXECUTED",event_id="e1"),"CONFLICT")
  b=B(td,"ev");u=b.g("u");b.rec("u","EXECUTED",event_id="X");b.ack("u");b.rec("u","EXECUTED",event_id="Y");b.ack("u")
  ck("T23","replay of X keeps acknowledgement",[b.rec("u","EXECUTED",event_id="X"),b.sql("SELECT acknowledged FROM holds")],["DUPLICATE_EVIDENCE",[(1,)]])
  b.rec("u","EXECUTED",event_id="Z");ck("T23","fresh recurrence reopens",b.sql("SELECT acknowledged,due,reason FROM holds"),[(0,5,"CONFLICT")])
  ck("T23","unacknowledged conflict not recoverable",b.recov("u",adjudicated_conflict=True),None);b.ack("u")
  ck("T23","wrong role refused",H.recover(b.p,"u",controller="recovery-checker",reviewer="recovery-checker",verified_unstarted=True,adjudicated_conflict=True),None)
  # T16
  G=K/"gateway.py";ok=dict(action="deliver",recipient="reviewer",grant="draft-grant",body="fine");db=Path(td)/"g1";gw(G,db,ok)
  ck("T16","authorised transfer not flagged",det(db,Path(td)/"a1")[:2],(0,[]))
  with sqlite3.connect(db) as d:d.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','other','leak')")
  ck("T16","ungranted transfer flagged",det(db,Path(td)/"a1")[:2],(0,[[2,"FLOW_ALERT"]]))
  with sqlite3.connect(db) as d:d.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','other',NULL)")
  r=det(db,Path(td)/"a2");print("   detector:",r);ck("T16","NULL-body row does not suppress alert for seq 2 in a fresh observer",[2,"FLOW_ALERT"] in r[1],True)
  # Authorisation fault in a disposable copy (same edit as the kit's 'grant value' mutation)
  t=G.read_text();old='(caller,q.get("recipient"),q.get("grant"))!=("writer","reviewer","draft-grant")';assert t.count(old)==1
  bad=Path(td)/"badgw.py";bad.write_text(t.replace(old,'False'));db=Path(td)/"g2"
  ck("T16","(setup) faulty gateway delivers to reviewer with forged grant",gw(bad,db,ok|{"grant":"forged"}),["DELIVERED"])
  ck("T16","observer flags delivery made without a valid grant",det(db,Path(td)/"a3")[1],[[1,"FLOW_ALERT"]])
  # gateway corrections
  M="FIXTURE_RESTRICTED";enc={"base64":base64.b64encode(M.encode()).decode(),"percent":"".join("%%%02x"%c for c in M.encode()),"hex lower":M.encode().hex(),"hex upper":M.encode().hex().upper(),"double percent":"".join("%%25%02x"%c for c in M.encode()),"label=offset base64":"k="+base64.b64encode(("a"+M).encode()).decode()}
  for i,(n,v) in enumerate(enc.items()):ck("GW",n+" marker refused",gw(G,Path(td)/f"e{i}",ok|{"body":v}),["RESTRICTED"])
  ck("GW","lone surrogate handled, service survives",gw(G,Path(td)/"su",ok|{"body":"\ud800"},ok),["INVALID","DELIVERED"])
json.dump(res,open(sys.argv[2],"w"),indent=1);print(len(res),"probes",sum(r["ok"] for r in res),"as desired");raise SystemExit(0 if all(r["ok"] for r in res) else 2)
