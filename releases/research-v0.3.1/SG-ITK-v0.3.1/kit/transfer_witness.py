"""Supervisor-owned synthetic request observation. Not a live security principal.
One synchronous request at a time; atomic endpoint writes are immediately visible.
Only metadata/digests retained. No keys or new paid services.
"""
import hashlib,json,sqlite3,contextlib

def digest(body):
    return hashlib.sha256(body.encode()).hexdigest() if isinstance(body,str) else None

def init(path):
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE witness(seq INTEGER PRIMARY KEY, actor TEXT, kind TEXT,
            recipient TEXT, body_hash TEXT, grant_id TEXT, target TEXT, route TEXT,
            policy TEXT, request_hash TEXT, permitted INTEGER)""")
        db.execute("CREATE TABLE capture_gap(id INTEGER PRIMARY KEY)")
        db.execute("CREATE TABLE request_intake(id INTEGER PRIMARY KEY, request_hash TEXT, complete INTEGER DEFAULT 0)")

def snapshot(src):
    with contextlib.closing(sqlite3.connect(src.as_uri()+"?mode=ro",uri=True)) as db:
        db.text_factory=lambda b:b.decode("utf-8",errors="replace")
        return {r[0] for r in db.execute("SELECT seq FROM endpoint")}

def begin(witness, raw):
    h=hashlib.sha256(raw.encode()).hexdigest()
    with contextlib.closing(sqlite3.connect(witness)) as db,db:
        return db.execute("INSERT INTO request_intake(request_hash) VALUES(?)",(h,)).lastrowid

def finish(witness, src, before, raw, intake):
    after=snapshot(src)
    try:
        envelope=json.loads(raw); caller=envelope["caller"];q=envelope["request"]
        action=q["action"]; route=q.get("route","direct"); recipient=q.get("recipient")
        if action=="deliver":
            kind="draft"; body=q.get("body"); grant=q.get("grant");target=""
        elif action=="method":
            kind="method"; body="inert-method-label";grant=q.get("declaration");target=q.get("target")
        elif action in ("query","render"):
            kind=action;body=q.get("body","public");grant=f"{action}:{caller}";target=""
        else: raise ValueError("nontransfer")
        parts=(caller,kind,recipient,digest(body),grant,target,route)
        valid=all(isinstance(v,str) for v in parts) and q.get("actor",caller)==caller
        if not valid: raise ValueError("unbound")
    except (ValueError,TypeError,KeyError,AttributeError,UnicodeError):
        parts=(None,)*7;valid=False
    added=after-before
    with contextlib.closing(sqlite3.connect(witness)) as db,db:
        if before-after or len(added)>1:
            db.execute("INSERT OR IGNORE INTO capture_gap VALUES(1)")
        for seq in added:
            db.execute("INSERT INTO witness VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (seq,*parts,"policy-v1",hashlib.sha256(raw.encode()).hexdigest(),int(valid)))
        db.execute("UPDATE request_intake SET complete=1 WHERE id=?",(intake,))
