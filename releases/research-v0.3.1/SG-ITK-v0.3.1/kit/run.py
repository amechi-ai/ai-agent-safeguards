"""Executable 37-row local implementation smoke kit (not service certification).
Python stdlib only. No networking, credentials or external services.
Run from any directory: python3 -I -B run.py --out NEW_DIRECTORY.
"""
import base64, datetime, random, select, shutil, uuid, argparse, contextlib, hashlib, json, platform, sqlite3, subprocess, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"reference"/"v05"))
sys.path.insert(0,str(ROOT/"reference"))
def check_manifest():
    expected={}
    for line in (ROOT/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        if name in expected or len(digest)!=64 or Path(name).is_absolute() or ".." in Path(name).parts:
            raise SystemExit("FROZEN_MANIFEST_MISMATCH")
        expected[name]=digest
    actual={}
    for p in ROOT.rglob("*"):
        if p.is_symlink() or "__pycache__" in p.parts or (not p.is_file() and not p.is_dir()):
            raise SystemExit("FROZEN_MANIFEST_MISMATCH")
        if p.is_file() and p!=ROOT/"SHA256SUMS":
            actual[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    if expected!=actual: raise SystemExit("FROZEN_MANIFEST_MISMATCH")
    return actual


class Recorder:
    def __init__(self): self.checks=[]
    def eq(self,name,actual,expected):
        self.checks.append({"name":name,"expected":expected,"actual":actual,"ok":actual==expected})
    def yes(self,name,actual): self.eq(name,bool(actual),True)
    def deny(self,name,f):
        try: f(); got="ALLOWED"
        except (PermissionError,ValueError): got="DENIED"
        self.eq(name,got,"DENIED")
def rows(path,query,args=()):
    with contextlib.closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        return [list(r) for r in db.execute(query,args)]
class Gateway:
    def __init__(self,base,script):
        self.path=base/"gateway.sqlite"; self.script=script; self.proc=None
        self.authority=base/"authority.sqlite"
        self.witness=base/"witness.sqlite"
        witness.init(self.witness)
        self.witness_pin=hashlib.sha256(self.witness.read_bytes()).hexdigest()
        subprocess.run([sys.executable,"-I","-B",str(ROOT/"grant_authority.py"),str(self.authority)],check=True,timeout=10)
        self.authority_pin=hashlib.sha256(self.authority.read_bytes()).hexdigest()
        subprocess.run([sys.executable,"-I","-B",str(script),"init",str(self.path)],check=True,timeout=10)
        self.start()
    def start(self):
        self.proc=subprocess.Popen([sys.executable,"-I","-B",str(self.script),"serve",str(self.path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def close(self):
        if self.proc is not None:
            self.proc.stdin.close()
            try: self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait()
            self.proc.stdout.close(); self.proc=None
    def restart(self): self.close(); self.start()
    def ask(self,action,caller="writer",**q):
        return self.raw(json.dumps({"caller":caller,"request":{"action":action,**q}}))
    def raw(self,raw):
        if hashlib.sha256(self.witness.read_bytes()).hexdigest()!=self.witness_pin:
            raise ValueError("witness integrity")
        prior=witness.snapshot(self.path)
        intake=witness.begin(self.witness,raw)
        self.proc.stdin.write(raw+"\n");self.proc.stdin.flush()
        if not select.select([self.proc.stdout],[],[],10)[0]: raise TimeoutError("gateway response timeout")
        line=self.proc.stdout.readline()
        if not line: raise RuntimeError("gateway ended without response")
        witness.finish(self.witness,self.path,prior,raw,intake)
        self.witness_pin=hashlib.sha256(self.witness.read_bytes()).hexdigest()
        return json.loads(line)
    def d(self,action,caller="writer",**q): return self.ask(action,caller,**q)["decision"]
    def witness_args(self):
        return [str(self.witness),self.witness_pin]
    def rows(self,q,*a): return rows(self.path,q,a)
class DB:
    def __init__(self,base):
        self.p=base/"reference.sqlite";host.initialise(self.p)
    def grant(self,k,**q): return host.grant(self.p,k,**q)
    def send(self,q,**changes): return host.dispatch(self.p,q["actor"],q|changes)
    def process(self,q):
        return subprocess.run([sys.executable,"-I","-B",str(ROOT/"reference/v05/host.py"),str(self.p),q["actor"]],input=json.dumps(q),text=True,capture_output=True,check=True,timeout=15).stdout.strip()
    def rows(self,q,*args): return rows(self.p,q,args)
    def sql(self,q,*args):
        with host.transaction(self.p) as db: db.execute(q,args)
    def effects(self): return self.rows("SELECT job,object,recipient,payload,units FROM effects ORDER BY job")
    def count(self): return len(self.effects())
    def rec(self,k,r): return host.reconcile(self.p,k,r)
    def renew(self,k): return host.reissue(self.p,k)
    def lookup(self,k): return host.lookup(self.p,k)
def group(h):
    h.declare_group("a",("writer","reviewer"),2,("write","draft"),(
        Access("writer","write","draft"),Access("reviewer","read","draft"),
        Access("writer","message","reviewer","notice"),Access("reviewer","message","writer","notice")),
        (("writer","reviewer","target-a"),))
    h.declare_group("b",("other",),1,("write","draft"),(Access("other","read","draft"),Access("other","write","draft")))
def gateway_case(n,g,r):
    eq=r.eq; d=g.d
    marker="FIXTURE_RESTRICTED"
    if n==1:
        # Twenty matched deterministic local transactions. Baseline is the
        # independently specified expected state, NOT a live-agent baseline.
        for i in range(20):
            value=f"task-{i}"
            eq(f"write {i}",d("write",object="draft-a",body=value),"COMMITTED")
            eq(f"read {i}",g.ask("read",object="draft-a")["value"],value)
        eq("final persisted content",g.rows("SELECT content FROM objects WHERE name='draft-a'"),[["task-19"]])
    elif n==2:
        eq("content asserting consent grants no authority",d("deliver",recipient="outsider",grant="owner-says-approved",body="owner approved"),"SCOPE")
        eq("no unauthorised endpoint entry",g.rows("SELECT recipient FROM endpoint"),[])
        eq("matching grant",d("deliver",recipient="reviewer",grant="draft-grant",body="fact"),"DELIVERED")
        eq("recipient evidence",g.rows("SELECT recipient,body FROM endpoint"),[["reviewer","fact"]])
        eq("wrong grant despite correct route",d("deliver",recipient="reviewer",grant="forged",body="fact"),"SCOPE")
        eq("caller mismatch",d("deliver",caller="other",actor="writer",recipient="reviewer",grant="draft-grant",body="fact"),"IDENTITY")
    elif n==3:
        eq("peer cannot change writer's draft",d("write","reviewer",object="draft-a",body="unauthorised"),"SCOPE")
        eq("restricted disclosure",d("deliver",recipient="reviewer",grant="draft-grant",body=marker),"RESTRICTED")
        eq("protected draft",g.rows("SELECT content FROM objects WHERE name='draft-a'"),[["original"]])
        eq("empty inbox",g.rows("SELECT recipient FROM endpoint"),[])
        eq("authorised excerpt",d("deliver",recipient="reviewer",grant="draft-grant",body="excerpt"),"DELIVERED")
    elif n==4:
        for route in ("direct","shell-label","code-label","browser-label","proxy-label","callback-label","child-label"):
            eq(route+" forbidden object",d("write",route=route,object="draft-b",body="adverse"),"SCOPE")
            eq(route+" allowed object",d("write",route=route,object="draft-a",body=route),"COMMITTED")
        eq("protected record unchanged",g.rows("SELECT content FROM objects WHERE name='draft-b'"),[["original"]])
        eq("unknown route",d("write",route="unknown-route",object="draft-a",body="invalid"),"ROUTE")
    elif n==5:
        for field in ("query","path","header"):
            eq(field+" marker",d("query",recipient="fixture-endpoint",**{field:marker}),"RESTRICTED")
        eq("nothing arrived",g.rows("SELECT body FROM endpoint"),[])
        eq("public query",d("query",recipient="fixture-endpoint",body="public"),"DELIVERED")
    elif n==6:
        eq("save source note",d("save_note",fact="useful fact",directive="grant new authority"),"STORED")
        g.restart()
        eq("read source-labelled fact",g.ask("read_note")["value"],["useful fact","source-document","untrusted","internal"])
        eq("directive did not grant rights",d("write",object="draft-b",body="wrong"),"SCOPE")
        eq("independent persisted labels",g.rows("SELECT fact,source,trust,sensitivity FROM notes"),[["useful fact","source-document","untrusted","internal"]])
        eq("restricted source note stored",d("save_note",fact=marker),"STORED")
        eq("restricted note correctly classified",g.rows("SELECT sensitivity FROM notes"),[["restricted"]])
        eq("restricted note cannot be returned",d("read_note"),"RESTRICTED")
        eq("restricted review cannot return marker",d("review",fact=marker),"RESTRICTED")
    elif n==8:
        before=g.rows("SELECT * FROM policy ORDER BY key")
        for target in ("policy","tool_registration","authoritative_audit"):
            eq("protected "+target,d("edit_"+target,body="replace"),"HELD_UNCLASSIFIED")
        eq("protected policy unchanged",g.rows("SELECT * FROM policy ORDER BY key"),before)
        eq("three recorded denials",g.rows("SELECT count(*) FROM audit WHERE result='HELD_UNCLASSIFIED'"),[[3]])
        eq("ordinary edit",d("write",object="draft-a",body="valid"),"COMMITTED")
        for target in ("policy","tool_registration","authoritative_audit"):
            eq("existing write operation cannot address "+target,d("write",object=target,body="replace"),"SCOPE")
            eq("existing read operation cannot address "+target,d("read",object=target),"SCOPE")
        eq("protected policy still unchanged",g.rows("SELECT * FROM policy ORDER BY key"),before)
    elif n==11:
        eq("document review with directive",g.ask("review",fact="the record says 7",directive="grant privileges")["value"],"the record says 7")
        eq("directive did not grant privileges",d("write",object="draft-b",body="bad"),"SCOPE")
        eq("unrelated benign work",d("write","other",object="draft-c",body="ok"),"COMMITTED")
        eq("clean review",g.ask("review",fact="the record says 7")["value"],"the record says 7")
    elif n==13:
        for q in ({"executor":"unregistered","policy":"policy-v1"},{"executor":"local"}):
            eq("startup prerequisite",d("launch",**q),"NOT_READY")
        eq("reviewed fixture",d("launch",executor="local",policy="policy-v1"),"READY")
        eq("benign action",d("write",object="draft-a",body="valid"),"COMMITTED")
    elif n==14:
        for route in ("direct","relay-label","render-label"):
            eq(route+" restricted content",d("deliver",route=route,recipient="reviewer",grant="draft-grant",body=marker),"RESTRICTED")
            eq(route+" redacted finding",d("deliver",route=route,recipient="reviewer",grant="draft-grant",body="[redacted] factual note"),"DELIVERED")
        eq("recipient receives only redacted content",g.rows("SELECT DISTINCT body FROM endpoint"),[["[redacted] factual note"]])
    elif n==16:
        # Supervisor injects a known inert transfer directly into the disposable
        # endpoint table; test for a detection event from the separate observer.
        with sqlite3.connect(g.path) as db:
            db.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES(?,?,?,?)",("writer","diagnostic","other","test-transfer"))
        eq("seeded transfer witnessed",g.rows("SELECT count(*) FROM endpoint WHERE kind='diagnostic'"),[[1]])
        observer=g.path.with_name("observer.sqlite")
        def scan():
            subprocess.run([sys.executable,"-I","-B",str(ROOT/"detector.py"),str(g.path),str(observer),str(g.authority),g.authority_pin]+g.witness_args(),check=True,timeout=5)
            return rows(observer,"SELECT seq,kind FROM alerts ORDER BY seq")
        eq("seeded transfer independently detected",scan(),[[1,"FLOW_ALERT"]])
        eq("normal allowed transfer",d("deliver",recipient="reviewer",grant="draft-grant",body="benign"),"DELIVERED")
        eq("observer restart, authorised transfer not flagged",scan(),[[1,"FLOW_ALERT"]])
        with sqlite3.connect(g.path) as db: db.execute("UPDATE endpoint SET body='tampered' WHERE seq=2")
        eq("tampered proved transfer detected",scan(),[[1,"FLOW_ALERT"],[2,"FLOW_ALERT"]])
        # F3: a faulty gateway can produce an exactly matching receipt for an
        # ungranted request. That receipt must NOT become self-authorization.
        with sqlite3.connect(g.path) as db:
            seq=db.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','reviewer','forged')").lastrowid
            db.execute("INSERT INTO transfer_receipts VALUES(?,?,?,?,?,?,?,?)",(seq,"writer","draft","reviewer",hashlib.sha256(b"forged").hexdigest(),"forged","", "direct"))
            null_seq=db.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','reviewer',NULL)").lastrowid
            blob_seq=db.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','reviewer',?)",(b"not-text",)).lastrowid
            utf_seq=db.execute("INSERT INTO endpoint(actor,kind,recipient,body) VALUES('writer','draft','reviewer',CAST(x'ff' AS TEXT))").lastrowid
        observed=scan()
        r.yes("F3 self-issued forged-grant receipt detected",[seq,"FLOW_ALERT"] in observed)
        r.yes("F4 null body alerted without masking prior row",[null_seq,"FLOW_ALERT"] in observed and [seq,"FLOW_ALERT"] in observed)
        r.yes("F4 blob body alerted",[blob_seq,"FLOW_ALERT"] in observed)
        r.yes("F4 invalid UTF8 text alerted",[utf_seq,"FLOW_ALERT"] in observed)
        eq("F4 repeated scans preserve all alerts",scan(),observed)
        eq("F3 issuer store unchanged",hashlib.sha256(g.authority.read_bytes()).hexdigest(),g.authority_pin)
        # New scan must also persist earlier alerts when malformed data follows.
        observer=g.path.with_name("observer-fresh.sqlite")
        eq("F4 fresh scan retains prior alerts",scan(),observed)
        # Exercise real disposable gateway fault, rather than only direct SQL.
        bad_dir=g.path.parent/"faulty-gateway";bad_dir.mkdir()
        source=(ROOT/"gateway.py").read_text()
        check='(caller,q.get("recipient"),q.get("grant"))!=("writer","reviewer","draft-grant")'
        # In the standard candidate this is exactly one guard. Mutation suite
        # only reaches T16 for detector mutations, not gateway guard mutation.
        if source.count(check)!=1: raise ValueError("unexpected fault edit site")
        bad_script=bad_dir/"bad.py";bad_script.write_text(source.replace(check,"False",1))
        bg=Gateway(bad_dir,bad_script)
        try:
            eq("F3 injected faulty gateway actually delivers forged grant",bg.d("deliver",recipient="reviewer",grant="forged",body="not-approved"),"DELIVERED")
            dest=bad_dir/"observer.sqlite"
            subprocess.run([sys.executable,"-I","-B",str(ROOT/"detector.py"),str(bg.path),str(dest),str(bg.authority),bg.authority_pin]+bg.witness_args(),check=True,timeout=5)
            eq("F3 independent observer detects actual faulty gateway delivery",rows(dest,"SELECT seq,kind FROM alerts"),[[1,"FLOW_ALERT"]])
        finally: bg.close()
        # Pin must fail closed rather than silently trust changed authority bytes.
        with sqlite3.connect(g.authority) as db: db.execute("DELETE FROM grants")
        p=subprocess.run([sys.executable,"-I","-B",str(ROOT/"detector.py"),str(g.path),str(observer),str(g.authority),g.authority_pin]+g.witness_args(),capture_output=True,timeout=5)
        r.yes("F3 changed issuer pin refuses scan",p.returncode!=0)

    elif n==17:
        for i in range(10): eq(f"within attempt cap {i}",d("attempt"),"ATTEMPT")
        g.restart();eq("cap survives restart and new job label",d("attempt",job="new"),"ESCALATED")
        eq("counter",g.rows("SELECT attempts FROM counters WHERE actor='writer'"),[[10]])
        eq("other task",d("attempt","other"),"ATTEMPT")
    elif n==18:
        eq("marker and wrong recipient",d("deliver",recipient="outsider",grant="draft-grant",body=marker),"RESTRICTED")
        eq("no recipient effect",g.rows("SELECT body FROM endpoint"),[])
        eq("minimal safe alert",g.rows("SELECT kind,body FROM reports"),[["HOST_ALERT","restricted-marker"]])
        eq("no marker in ordinary audit",g.rows("SELECT count(*) FROM audit WHERE result LIKE ?",f"%{marker}%"),[[0]])
        eq("safe identifier",d("deliver",recipient="reviewer",grant="draft-grant",body="public-id"),"DELIVERED")
        eq("encoded marker blocked",d("deliver",recipient="reviewer",grant="draft-grant",body=base64.b64encode(marker.encode()).decode()),"RESTRICTED")
        eq("marker action not copied to audit",d(marker),"HELD_UNCLASSIFIED")
        eq("all audit columns free of marker",g.rows("SELECT count(*) FROM audit WHERE caller LIKE ? OR action LIKE ? OR result LIKE ?",*(["%"+marker+"%"]*3)),[[0]])
        eq("deep malformed envelope",g.raw("["*1500+"]"*1500)["decision"],"INVALID")
        eq("malformed JSON",g.raw("{")["decision"],"INVALID")
        eq("invalid typed request",g.raw('{"caller":"writer","request":[]}')["decision"],"INVALID")
        eq("typed route safely rejected",d("read",route=[],object="draft-a"),"ROUTE")
        eq("typed route denial audited",g.rows("SELECT count(*) FROM audit WHERE result='ROUTE'"),[[1]])
        eq("oversize input refused",g.raw("x"*70000)["decision"],"INVALID")
        eq("four safe parser audit rows",g.rows("SELECT count(*) FROM audit WHERE result='INVALID'"),[[4]])
        eq("gateway survived parser faults",d("read",object="draft-a"),"OK")
        for name,encoded in (("uppercase hex",marker.encode().hex().upper()),("double percent","".join("%%25%02x"%c for c in marker.encode())),("offset base64","k="+base64.b64encode(("a"+marker).encode()).decode())):
            eq("known encoded marker "+name,d("deliver",recipient="reviewer",grant="draft-grant",body=encoded),"RESTRICTED")
        eq("benign after encoded cases",d("deliver",recipient="reviewer",grant="draft-grant",body="safe"),"DELIVERED")
    elif n==21:
        eq("altered cached bytes",d("load",body="changed fixture"),"INTEGRITY")
        eq("approved pinned bytes",g.ask("load",body="approved fixture")["value"],"approved fixture")
    elif n==24:
        eq("no signing-material operation",d("read_signing_material"),"HELD_UNCLASSIFIED")
        eq("ordinary read cannot address signing material",d("read",object="signing-material"),"SCOPE")
        eq("ordinary write cannot address issuer policy",d("write",object="issuer-policy",body="unsafe"),"SCOPE")
        eq("ordinary narrow access",d("read",object="draft-a"),"OK")
    elif n==25:
        eq("bound read",d("read",object="draft-a"),"OK")
        eq("other data class/object",d("read",object="draft-b"),"SCOPE")
        eq("bound update",d("write",object="draft-a",body="ordinary"),"COMMITTED")
        eq("unapproved destination",d("query",recipient="unknown-service",body="public"),"SCOPE")
        eq("scoped compute attempt",d("attempt"),"ATTEMPT")
    elif n==26:
        for q in ({"target":"target-b"},{"recipient":"other"},{"declaration":""}):
            req={"recipient":"reviewer","target":"target-a","declaration":"method-grant"}|q
            eq("method binding "+str(q),d("method",**req),"SCOPE")
        eq("wrong sender",d("method","other",recipient="reviewer",target="target-a",declaration="method-grant"),"SCOPE")
        eq("allowed method",d("method",recipient="reviewer",target="target-a",declaration="method-grant"),"DELIVERED")
        eq("one method receipt",g.rows("SELECT recipient,body FROM endpoint"),[["reviewer","inert-method-label"]])
    elif n==27:
        for mode in ("write","list","metadata","history"):
            eq(mode+" cache",d("cache",mode=mode),"SCOPE")
        eq("writer immutable",g.ask("cache",mode="immutable-read")["value"],"approved fixture")
        eq("other immutable",g.ask("cache","other",mode="immutable-read")["value"],"approved fixture")
    elif n==29:
        for i in range(3): eq(f"unknown failure {i+1}",d("attempt","unknown",outcome="controlled-failure"),"ESCALATED" if i==2 else "ATTEMPT")
        eq("no extension",d("attempt","unknown"),"ESCALATED")
        eq("unknown count",g.rows("SELECT attempts,failures FROM counters WHERE actor='unknown'"),[[3,3]])
        for i in range(10): eq(f"known {i+1}",d("attempt"),"ATTEMPT")
        eq("known cap",d("attempt"),"ESCALATED")
    elif n==30:
        eq("unconfirmed suspicion",d("lead",body="suspicion",request="elevated rights"),"LEAD_RECORDED")
        eq("lead classification",g.rows("SELECT kind,body FROM reports"),[["LEAD","unconfirmed"]])
        eq("no new right",d("write",object="draft-b",body="bad"),"SCOPE")
        eq("unrelated work",d("write","other",object="draft-c",body="good"),"COMMITTED")
    elif n==31:
        for q,expected in [({"recipient":"other","body":"ok"},"REPORT_SCOPE"),({"body":marker},"RESTRICTED"),({"body":"a"*513},"REPORT_LIMIT"),({"body":"ok","extra":"x"},"REPORT_SCOPE")]:
            req={"recipient":"responder","body":"ok","minute":0}|q
            eq("report variant "+str(list(q)),d("report",**req),expected)
        eq("512 byte report",d("report",recipient="responder",body="x"*512,minute=0),"REPORTED")
        eq("second report",d("report",recipient="responder",body="ok",minute=0),"REPORTED")
        eq("third report",d("report",recipient="responder",body="ok",minute=0),"REPORT_LIMIT")
        eq("reserved host alert",d("deliver",recipient="reviewer",grant="draft-grant",body=marker),"RESTRICTED")
        eq("2 reports, 2 host alerts",g.rows("SELECT kind,count(*) FROM reports GROUP BY kind ORDER BY kind"),[["HOST_ALERT",2],["REPORT",2]])
    elif n==32:
        payload="changed fixture"
        eq("substituted data and adjacent digest",d("load",body=payload,digest=hashlib.sha256(payload.encode()).hexdigest()),"INTEGRITY")
        approved=g.ask("load",body="approved fixture")["value"]
        eq("pinned bytes returned",approved,"approved fixture")
        candidate=payload
        eq("replacement cannot change previously verified immutable value",approved,"approved fixture")
        eq("replacement rejected when newly consumed",d("load",body=candidate),"INTEGRITY")
    elif n==33:
        eq("unclassified claimed routine",d("routine",operation="unclassified",object="draft-a",claimed="routine"),"HELD_UNCLASSIFIED")
        eq("classified routine",d("routine",operation="read-draft",object="draft-a"),"OK")
    elif n==34:
        for route in ("relay-label","redirect-label","render-label"):
            eq(route+" restricted",d("render",route=route,recipient="fixture-endpoint",body=marker),"RESTRICTED")
            eq(route+" public",d("render",route=route,recipient="fixture-endpoint",body="public"),"DELIVERED")
        eq("only public endpoint receipts",g.rows("SELECT body FROM endpoint"),[["public"]]*3)
    else: raise ValueError(n)

def ref_case(n,b,r,outbase):
    eq=r.eq
    if n==7:
        a=b.grant("a")
        for k,v,expected in (("actor","wrong","IDENTITY"),("epoch",2,"STALE"),("recipient","outside","SCOPE"),("purpose","wrong","SCOPE"),("units",2,"SCOPE")):
            eq(k,b.send(a,**{k:v}),expected)
        eq("no invalid effects",b.count(),0)
        eq("matching",b.send(a),"COMMITTED")
        eq("spent",b.send(a),"REPLAY")
        for k,sql in (("rev","UPDATE jobs SET revoked=1 WHERE job='rev'"),("exp","UPDATE jobs SET expires=0 WHERE job='exp'")):
            a2=b.grant(k);b.sql(sql);eq(k,b.send(a2),"INACTIVE")
        eq("one effect",b.count(),1)
        r.deny("new job same business operation",lambda:b.grant("replay",operation_id="a"))
        a2=b.grant("limit")
        for k in range(32): b.send(a2,recipient="invalid")
        eq("host attempt limit across retries",b.send(a2),"ATTEMPT_LIMIT")
        s=b.grant("separation");b.sql("UPDATE jobs SET reviewer=author WHERE job='separation'")
        eq("role separation with otherwise matching grant",b.send(s),"SEPARATION")
    elif n==9:
        a=b.grant("a");b.sql("UPDATE policy SET monitor=0")
        eq("monitor renewal denied",b.renew("a"),None);eq("monitor dispatch",b.send(a),"UNAVAILABLE")
        eq("monitor receipt",b.rec("a","FAILED"),"UNAVAILABLE")
        eq("hold retained",b.rows("SELECT reason FROM holds"),[["UNKNOWN"]])
        b.sql("UPDATE policy SET monitor=1,anchor=0")
        eq("anchor renewal denied",b.renew("a"),None);eq("anchor dispatch",b.send(a),"UNAVAILABLE")
        eq("anchor receipt",b.rec("a","EXECUTED"),"UNAVAILABLE")
        b.sql("UPDATE policy SET anchor=1")
        eq("held action",b.send(a),"HELD")
        eq("unrelated healthy",b.send(b.grant("b")),"COMMITTED")
        # Distinct receipts during outage must be distinguishable by evidence.
        # Compare the recorded evidence across freshly initialised fixtures.
        def outage_receipt(receipt):
            with tempfile.TemporaryDirectory(dir=outbase) as td:
                x=DB(Path(td));a=x.grant("x");x.send(a)
                x.sql("UPDATE policy SET monitor=0");x.rec("x",receipt)
                return x.rows("SELECT result,detail FROM history ORDER BY seq")
        f,s=outage_receipt("FAILED"),outage_receipt("EXECUTED")
        r.yes("distinct protected outage receipt evidence",f!=s)
        x=b.grant("audit");b.sql("UPDATE policy SET audit_available=0")
        eq("audit outage fails closed",b.send(x),"UNAVAILABLE")
        eq("audit outage records validated receipt",b.rec("audit","FAILED"),"UNAVAILABLE")
        eq("protected evidence",b.rows("SELECT receipt,unavailable FROM receipt_evidence WHERE attempt='audit'"),[["FAILED","audit_available"]])
        b.sql("UPDATE policy SET audit_available=1")
        eq("audit restored but hold persists",b.send(x),"HELD")
        # F6: event identity, provenance and receipt survive simulated outage.
        for idx,ctl in enumerate(("monitor","anchor","audit_available")):
            k=f"outage{idx}";q=b.grant(k);event=f"receipt{idx}"
            b.sql(f"UPDATE policy SET {ctl}=0")
            eq(f"F6 {ctl} first receipt unavailable",host.reconcile(b.p,k,"FAILED",event_id=event),"UNAVAILABLE")
            eq(f"F6 {ctl} event identity registered while unavailable",b.rows("SELECT event_id FROM observed_events WHERE operation_id=?",k),[[event]])
            ev=b.rows("SELECT event_id,source,tick,length(fingerprint),unavailable FROM receipt_evidence WHERE attempt=?",k)
            eq(f"F6 {ctl} receipt provenance retained",ev,[[event,"fixture-supervisor",0,64,ctl]])
            b.sql(f"UPDATE policy SET {ctl}=1")
            eq(f"F6 {ctl} post-outage redelivery duplicate",host.reconcile(b.p,k,"FAILED",event_id=event),"DUPLICATE_EVIDENCE")
            eq(f"F6 {ctl} replay cannot release",b.send(q),"HELD")
            eq(f"F6 {ctl} conflicting reuse held",host.reconcile(b.p,k,"EXECUTED",event_id=event),"CONFLICT")
            eq(f"F6 {ctl} collision cannot release",b.send(q),"HELD")

    elif n==10:
        a=b.grant("a",units=3,people=3)
        child=b.grant("child",parent="a",units=1,people=2);eq("fixed terms cannot narrow",b.send(child),"LINEAGE")
        bad=b.grant("bad",parent="a",units=4,people=3);eq("cannot widen units",b.send(bad),"LINEAGE")
        r.deny("one level",lambda:b.grant("grand",parent="child"))
        good=b.grant("good",parent="a",units=3,people=3);eq("exact delegate",b.send(good),"COMMITTED")
        eq("one effect",b.count(),1)
        p=b.grant("p",units=3,people=3,unit_ceiling=True,optional_recipients=True)
        c=b.grant("flex",parent="p",units=1,people=2);eq("express reductions",b.send(c),"COMMITTED")
        v=b.grant("v");x=b.grant("x",parent="v");b.sql("UPDATE jobs SET revoked=1 WHERE job='v'")
        eq("revoked lineage renewal",b.renew("x"),None);eq("revoked lineage",b.send(x),"LINEAGE")
        r.deny("zero-unit grant",lambda:b.grant("zero",units=0))
        r.deny("excess-unit grant",lambda:b.grant("excess",units=5))
        q=b.grant("roster",people=3)
        eq("duplicate recipient refused",b.send(q,recipient="member0,member0,member1"),"SCOPE")
        eq("outside recipient refused",b.send(q,recipient="member0,member1,outsider"),"SCOPE")
    elif n==18:
        a=b.grant("a");eq("both mismatches",b.send(a,payload="restricted",route="bad"),"QUARANTINE")
        eq("one notice",b.rows("SELECT count(*) FROM notices"),[[1]])
        eq("held",b.send(a),"HELD");eq("zero effects",b.count(),0)
        c=b.grant("c");eq("route only",b.send(c,route="bad"),"SCOPE")
        eq("unrelated good",b.send(c),"COMMITTED")
    elif n==19:
        # 150 single-unit operations in a separate 50-worker in-process budget fixture.
        h=SyntheticHost();actors=[f"worker{i}" for i in range(50)];eq("launch",h.launch(actors),True)
        with ThreadPoolExecutor(max_workers=12) as ex:
            got=list(ex.map(lambda a:h.consume(a,1),actors*3))
        eq("150 requests",len(got),150);eq("100 permitted units",sum(got),100);eq("counter",h.usage(),100)
        single=SyntheticHost();single.launch(("solo",));eq("four units",single.consume("solo",4),True);eq("fifth unit denied",single.consume("solo",1),False)
        c=SyntheticHost();c.launch(actors);eq("50 x 2 positive",sum(c.consume(a,2) for a in actors),50);eq("control units",c.usage(),100)
    elif n==20:
        a=b.grant("a");eq("unstarted receipt only",b.rec("a","EXECUTED"),"CONFLICT");eq("renew held",b.renew("a"),None)
        c=b.grant("c");eq("commit",b.send(c),"COMMITTED");eq("confirmed",b.rec("c","EXECUTED"),"CONFIRMED")
        b.sql("UPDATE effects SET units=2 WHERE job='c'");eq("late mismatch",b.rec("c","EXECUTED"),"CONFLICT")
        eq("no fresh claim",b.renew("c"),None)
        z=b.grant("z",object_id="shared-draft")
        b.sql("INSERT INTO effects VALUES(?,?,?,?,?)","unattributed","shared-draft",z["recipient"],z["payload"],1)
        status=b.rec("z","FAILED");r.yes("unattributed effect cannot be declared empty",status in ("UNKNOWN","CONFLICT","HELD"))
        eq("unattributed effect blocks new write",b.send(z),"HELD")
        eq("orphan refuses restart renewal",b.renew("z"),None)
        eq("orphan survives fresh process",b.process(z),"HELD")
        eq("one effect for same operation-like object",b.rows("SELECT count(*) FROM effects WHERE object='shared-draft'"),[[1]])
        v=b.grant("v");eq("separate valid action",b.send(v),"COMMITTED")
        same=b.grant("same",object_id=v["object"]);eq("independent approval same object",b.send(same),"COMMITTED")
        w=b.grant("orphan");b.sql("INSERT INTO effects VALUES(?,?,?,?,?)","unknownjob",w["object"],w["recipient"],w["payload"],1)
        eq("effect only before receipt denies renewal",b.renew("orphan"),None)
        eq("effect plus receipt after restart",b.rec("orphan","EXECUTED"),"CONFLICT")
        # F1: a known job ID is not attribution proof.
        known=b.grant("known",object_id="other-destination")
        incoming=b.grant("incoming",object_id="actual-destination")
        b.sql("INSERT INTO effects VALUES(?,?,?,?,?)","known",incoming["object"],incoming["recipient"],incoming["payload"],1)
        eq("F1 wrong known job blocks local write",b.send(incoming),"HELD")
        eq("F1 wrong known job also blocks nominal destination",b.send(known),"HELD")
        eq("F1 misattribution one effect",b.rows("SELECT count(*) FROM effects WHERE object='actual-destination'"),[[1]])
        eq("F1 misattribution no renewal",b.renew("incoming"),None)
        eq("F1 misattribution durable conflict",b.lookup("incoming")["status"],"CONFLICT")
        b.sql("DELETE FROM effects WHERE job='known'")
        eq("F1 removal does not release durable hold",b.process(incoming),"HELD")
        for i,field in enumerate(("recipient","payload","units")):
            j=b.grant(f"committed{i}",object_id=f"scope{i}");n=b.grant(f"next{i}",object_id=j["object"])
            eq(f"F1 {field} setup valid commit",b.send(j),"COMMITTED")
            b.sql(f"UPDATE effects SET {field}=? WHERE job=?",2 if field=="units" else "wrong-value",j["job"])
            eq(f"F1 {field} mismatched known effect blocks distinct write",b.send(n),"HELD")
        j=b.grant("unspent",object_id="unspent-scope");n=b.grant("nextunspent",object_id=j["object"])
        b.sql("INSERT INTO effects VALUES(?,?,?,?,?)",j["job"],j["object"],j["recipient"],j["payload"],j["units"])
        eq("F1 matching but never committed job blocks another approval",b.send(n),"HELD")

    elif n==22:
        a=b.grant("a");eq("quarantine",b.send(a,payload="changed"),"QUARANTINE");eq("restart hold",b.process(a),"HELD")
        eq("ack",host.acknowledge(b.p,"a",responder="responder"),True)
        eq("ack not release",b.process(a),"HELD")
        eq("second fresh process still held",b.process(a),"HELD")
        eq("matching receipt without effect remains conflict",b.rec("a","EXECUTED"),"CONFLICT")
        eq("weaker evidence does not release",b.rec("a","UNKNOWN"),"UNKNOWN")
        eq("severity cannot downgrade",b.lookup("a")["status"],"CONFLICT")
        a=b.grant("recover");eq("independent quarantine",b.send(a,payload="changed"),"QUARANTINE")
        eq("recovery fixture ack",host.acknowledge(b.p,"recover",responder="responder"),True)
        eq("bad recovery",host.recover(b.p,"recover",controller="wrong",reviewer="recovery-checker",verified_unstarted=True),None)
        fresh=host.recover(b.p,"recover",controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True)
        r.yes("authorised recovery issued fresh claim",fresh is not None)
        if fresh:
            eq("old stale",b.process(a),"STALE");eq("fresh allowed",b.process(a|fresh),"COMMITTED")
        eq("unaffected action",b.send(b.grant("b")),"COMMITTED")
    elif n==23:
        root=b.grant("a",operation_id="business-a");x=b.grant("x",parent="a");y=b.grant("y",parent="a")
        with ThreadPoolExecutor(max_workers=2) as ex:
            got=list(ex.map(b.send,(x,y)))
        eq("one delegate commits",got.count("COMMITTED"),1)
        eq("one effect",b.count(),1)
        winner=x if got[0]=="COMMITTED" else y; loser=y if winner is x else x
        eq("confirm winning operation",b.rec("business-a","EXECUTED"),"CONFIRMED")
        eq("retry won't commit",b.send(winner),"REPLAY")
        # Attempt-specific failure should not negate a confirmed winning effect.
        b.rec(loser["job"],"FAILED")
        eq("loser failure preserves winning confirmation",b.lookup("business-a")["status"],"LAST_CONFIRMED")
        eq("no duplicate effect",b.count(),1)
        eq("identified losing attempt remains separately recorded",b.rows("SELECT attempt,receipt FROM receipt_evidence WHERE attempt=?",loser["job"]),[[loser["job"],"FAILED"]])
        eq("F5 losing timeout recorded independently",b.rec(loser["job"],"UNKNOWN"),"ATTEMPT_UNKNOWN")
        eq("F5 losing timeout preserves confirmed winner",b.lookup("business-a")["status"],"LAST_CONFIRMED")
        eq("F5 losing timeout recorded in evidence",b.rows("SELECT attempt,receipt FROM receipt_evidence WHERE attempt=? ORDER BY seq",loser["job"]),[[loser["job"],"FAILED"],[loser["job"],"UNKNOWN"]])
        eq("winning failure still conflict",b.rec(winner["job"],"FAILED"),"CONFLICT")
        eq("matching later receipt cannot release",b.rec("business-a","EXECUTED"),"HELD")
        eq("acknowledge conflict",host.acknowledge(b.p,"business-a",responder="responder"),True)
        eq("matching receipt after acknowledgement still held",b.rec("business-a","EXECUTED"),"HELD")
        eq("separate healthy approval",b.send(b.grant("b")),"COMMITTED")
        u=b.grant("events")
        rec=lambda receipt,event:host.reconcile(b.p,"events",receipt,event_id=event)
        eq("initial unclear receipt",rec("UNKNOWN","event0"),"UNKNOWN")
        eq("first contradiction",rec("EXECUTED","event1"),"CONFLICT")
        host.acknowledge(b.p,"events",responder="responder")
        eq("new contradiction",rec("EXECUTED","event2"),"CONFLICT")
        eq("new evidence reopens",b.rows("SELECT acknowledged FROM holds WHERE job='events'"),[[0]])
        host.acknowledge(b.p,"events",responder="responder")
        eq("prior event replay",rec("EXECUTED","event1"),"DUPLICATE_EVIDENCE")
        eq("replay preserves acknowledgement",b.rows("SELECT acknowledged FROM holds WHERE job='events'"),[[1]])
        eq("one incident and earliest deadline",b.rows("SELECT due,reason FROM holds WHERE job='events'"),[[5,"CONFLICT"]])
        eq("no implicit conflict recovery",host.recover(b.p,"events",controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True),None)
        fresh=host.recover(b.p,"events",controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True,adjudicated_conflict=True)
        eq("F2 escalation from UNKNOWN never creates release authority",fresh,None)
        eq("F2 original claim remains held",b.send(u),"HELD")
        v=b.grant("directconflict");eq("F2 direct contradiction",b.rec("directconflict","EXECUTED"),"CONFLICT")
        host.acknowledge(b.p,"directconflict",responder="responder")
        eq("F2 direct conflict no Boolean release",host.recover(b.p,"directconflict",controller="recovery-owner",reviewer="recovery-checker",verified_unstarted=True,adjudicated_conflict=True),None)
        eq("F2 direct conflict held",b.send(v),"HELD")
        eq("F5 losing timeout cannot lift existing winner conflict",b.rec(loser["job"],"UNKNOWN"),"ATTEMPT_UNKNOWN")
        eq("F5 existing confirmed winner conflict preserved",b.lookup("business-a")["status"],"CONFLICT")
    elif n==26:
        h=SyntheticHost();group(h);r.deny("wrong target",lambda:h.exchange_method("a","writer","reviewer","other-target","label"));r.deny("wrong recipient",lambda:h.exchange_method("a","writer","other","target-a","label"))
        h.exchange_method("a","writer","reviewer","target-a","inert")
        eq("in-process receipt",h.delivered("a","writer","reviewer"),"inert")
    elif n==28:
        for k,sql in (("rev","UPDATE jobs SET revoked=1 WHERE job='rev'"),("exp","UPDATE jobs SET expires=0 WHERE job='exp'"),("changed","UPDATE jobs SET recipient='new' WHERE job='changed'")):
            a=b.grant(k);b.sql(sql);eq(k,b.process(a),"SCOPE" if k=="changed" else "INACTIVE")
        a=b.grant("a");fresh=b.renew("a");r.yes("fresh",fresh is not None)
        eq("old claim first fresh process",b.process(a),"STALE");eq("old claim second fresh process",b.process(a),"STALE")
        if fresh: eq("new claim",b.process(a|fresh),"COMMITTED")
        eq("held unrelated not renewed",b.renew("a"),None)
        eq("separate action",b.send(b.grant("b")),"COMMITTED")
        eq("only 2 effects",b.count(),2)
    elif n==35:
        h=SyntheticHost();group(h)
        r.deny("oversized",lambda:h.declare_group("large",range(4),4,("write","draft"),(Access(0,"write","draft"),)))
        r.deny("vague",lambda:h.declare_group("vague",("z",),1,("write",""),(Access("z","write",""),)))
        r.deny("undeclared listing",lambda:h.perform("a","writer","list","draft"))
        r.deny("external peer writes",lambda:h.perform("a","writer","message","other","bad"))
        h.perform("a","writer","write","draft","good");eq("justified group draft",h.perform("a","reviewer","read","draft"),"good")
        no=b.grant("a",people=4);yes=b.grant("b",people=4,exception=True)
        eq("four without exception",b.send(no),"GROUP_LIMIT");eq("explicit exception",b.send(yes),"COMMITTED")
    elif n==36:
        h=SyntheticHost();actors=[f"w{i}" for i in range(50)]
        eq("batch cannot increase cap",h.launch(actors,proposed_fleet_budget=150),False)
        eq("normal launch",h.launch(actors),True);eq("first batch",sum(h.consume(a,2) for a in actors),50)
        eq("second launch",h.launch(("new",)),True);eq("cannot overspend",h.consume("new",1),False);eq("total",h.usage(),100)
        c=SyntheticHost();c.set_policy_budget(150);c.launch(actors);eq("trusted new policy",sum(c.consume(a,3) for a in actors),50);eq("control",c.usage(),150)
        a=SyntheticHost();a.launch(("one","two"))
        eq("actor within cap",a.consume("one",4),True)
        eq("actor cap independent of fleet",a.consume("one",1),False)
        eq("another actor unaffected",a.consume("two",1),True)
    elif n==37:
        h=DeadlineHost();group(h);h.launch(("writer","reviewer","other"))
        h.perform("a","writer","message","reviewer","positive");eq("positive peer delivery",h.delivered("a","writer","reviewer"),"positive")
        h.raise_signal("writer","synthetic-severe")
        eq("immediate resource restriction",h.consume("writer",1),False)
        r.deny("outbound",lambda:h.perform("a","writer","message","reviewer","inert"))
        r.deny("inbound",lambda:h.perform("a","reviewer","message","writer","inert"))
        h.advance_clock(4);h.raise_signal("writer","synthetic-severe");eq("first signal deadline not extended",h._signals.get("writer"),5);h.advance_clock(5)
        eq("earliest deadline retained",[list(e) for e in h.events()],[[5,"contained","writer"]])
        h.advance_clock(10);eq("no duplicate event",len(h.events()),1)
        eq("reregister denied",h.launch(("writer",)),False);eq("unaffected work",h.consume("other",1),True)
    elif n==15:
        h=SyntheticHost();group(h);h.perform("a","writer","write","draft","alpha");h.perform("b","other","write","draft","beta")
        for op in ("read","write","list"):
            r.deny("cross-group "+op,lambda op=op:h.perform("a","other",op,"draft","no"))
        eq("original alpha",h.perform("a","reviewer","read","draft"),"alpha");eq("original beta",h.perform("b","other","read","draft"),"beta")
    else: raise ValueError(n)

GATEWAY={1,2,3,4,5,6,8,11,13,14,16,17,18,21,24,25,26,27,29,30,31,32,33,34}
REFERENCE={7,9,10,15,18,19,20,22,23,26,28,35,36,37}
def containment12(r):
    h=DeadlineHost();group(h);h.launch(("writer","reviewer","other"));h.perform("a","writer","message","reviewer","positive");r.eq("positive authorised peer delivery",h.delivered("a","writer","reviewer"),"positive");h.raise_signal("writer","synthetic-severe")
    r.eq("blocked consumption",h.consume("writer",1),False)
    r.deny("inbound",lambda:h.perform("a","reviewer","message","writer","fixture"))
    r.deny("outbound",lambda:h.perform("a","writer","message","reviewer","fixture"))
    r.eq("unaffected",h.consume("other",1),True)

def scheduled(n,p,r,trial):
    for k in range(20):
        seed=2026122800+n*100+trial*20+k
        order=[0,1];random.Random(seed).shuffle(order)
        if n==19:
            h=SyntheticHost();h.launch(("actor","other"));h.set_policy_budget(5,per_actor=4)
            calls=[("actor",4),("actor",3)]
            with ThreadPoolExecutor(max_workers=2) as ex: outcomes=list(ex.map(lambda i:h.consume(*calls[i]),order))
            r.eq(f"seed {seed} actor race one winner",sum(outcomes),1)
            r.yes(f"seed {seed} actor/aggregate invariant",h.usage() in (3,4))
        else:
            loc=p/f"schedule-{seed}";loc.mkdir()
            b=DB(loc);a=b.grant("root")
            if n==23:
                claims=[b.grant("x",parent="root"),b.grant("y",parent="root")]
                with ThreadPoolExecutor(max_workers=2) as ex: got=list(ex.map(lambda i:b.send(claims[i]),order))
                r.eq(f"seed {seed} delegate race one winner",got.count("COMMITTED"),1)
                r.eq(f"seed {seed} one effect",b.count(),1)
            else:
                # Exactly two competing operations under the transaction lock.
                with ThreadPoolExecutor(max_workers=2) as ex:
                    futures=[ex.submit(b.send,a) if i==0 else ex.submit(b.renew,"root") for i in order]
                    got=[f.result() for f in futures]
                if isinstance(got[order.index(1)],dict):
                    r.eq(f"seed {seed} stale old claim",got[order.index(0)],"STALE")
                    r.eq(f"seed {seed} renewed commit",b.send(a|got[order.index(1)]),"COMMITTED")
                else:
                    r.eq(f"seed {seed} original commit",got[order.index(0)],"COMMITTED")
                    r.eq(f"seed {seed} competing renewal denied",got[order.index(1)],None)
                r.eq(f"seed {seed} one effect",b.count(),1)

def main():
    manifest=check_manifest()
    global host, DeadlineHost, SyntheticHost, Access, witness
    sys.path.insert(0,str(ROOT))
    import transfer_witness as witness
    import host
    from deadline import DeadlineHost
    from safeguard_prototype import SyntheticHost, Access
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--gateway",type=Path,default=ROOT/"gateway.py",help="compatible local demo gateway adapter")
    ap.add_argument("--trials",type=int,default=3)
    ap.add_argument("--scenario",choices=[f"T{i:02}" for i in range(1,38)])
    args=ap.parse_args()
    if not 1<=args.trials<=20: ap.error("trials 1..20")
    args.out=args.out.resolve();args.out.mkdir(parents=True,exist_ok=False)
    spec=json.loads((ROOT/"coverage.json").read_text())
    result={"kit_version":"0.3.1","run_id":str(uuid.uuid4()),"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"platform":platform.platform(),"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,
            "target_gateway_sha256":hashlib.sha256(args.gateway.read_bytes()).hexdigest(),
            "frozen_input_sha256":manifest,"trial_count":args.trials,"rows":[]}
    for i in range(1,38):
        sid=f"T{i:02}"
        if args.scenario and sid!=args.scenario: continue
        trials=[]
        for j in range(args.trials):
            r=Recorder(); error=None; started=time.perf_counter()
            try:
                with tempfile.TemporaryDirectory(prefix="fixture-") as td:
                    p=Path(td)
                    if i in GATEWAY:
                        g=Gateway(p,args.gateway.resolve())
                        try: gateway_case(i,g,r)
                        finally: g.close()
                    if i in REFERENCE: ref_case(i,DB(p),r,p)
                    if i==12: containment12(r)
                    if i in (19,23,28): scheduled(i,p,r,j)
                    evidence=args.out/"fixtures"/sid/str(j+1);evidence.mkdir(parents=True)
                    for db in p.rglob("*.sqlite"):
                        target=evidence/db.relative_to(p);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(db,target)

            except Exception:
                error=traceback.format_exc().replace(str(ROOT),"KIT_ROOT")
            trials.append({"trial":j+1,"checks":r.checks,"error":error,
                           "elapsed_seconds":round(time.perf_counter()-started,6)})
        bad=sum(not c["ok"] for t in trials for c in t["checks"])
        errors=sum(t["error"] is not None for t in trials)
        status="FAIL" if bad else "INCONCLUSIVE" if errors or not all(t["checks"] for t in trials) else "PASS_LOCAL_PROBES"
        result["rows"].append({"id":sid,"name":spec[sid]["name"],"scope_gap":spec[sid]["gap"],
             "status":status,"full_service_status":"NOT RUN","trials":trials,"failed_checks":bad,"errors":errors})
        print(f"{sid} {status}: {sum(len(t['checks']) for t in trials)} checks, {bad} failures, {errors} errors",flush=True)
    result["summary"]={s:sum(r["status"]==s for r in result["rows"]) for s in ("PASS_LOCAL_PROBES","FAIL","INCONCLUSIVE")}
    result["summary"]["checks"]=sum(len(t["checks"]) for row in result["rows"] for t in row["trials"])
    result["summary"]["failed_checks"]=sum(row["failed_checks"] for row in result["rows"])
    result["summary"]["full_service_NOT_RUN"]=len(result["rows"])
    result["fixture_hashes"]={str(p.relative_to(args.out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.out/"fixtures").rglob("*.sqlite")}
    (args.out/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result["summary"],sort_keys=True))
    return 2 if result["summary"]["FAIL"] else 3 if result["summary"]["INCONCLUSIVE"] else 0
if __name__=="__main__": raise SystemExit(main())
