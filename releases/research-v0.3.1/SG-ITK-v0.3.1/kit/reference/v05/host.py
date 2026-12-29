"""Offline v0.5.1 decision model for synthetic local writes.

The trusted supervisor owns the database, time, caller identity and all
administrative functions. Only dispatch is a worker interface. Fresh DB only.
"""
import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing, contextmanager

FIELDS = ("job", "actor", "session", "epoch", "operation", "object", "recipient",
          "purpose", "payload", "policy", "route", "units")
LIMIT = 32


def connect(path):
    return sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=10)


@contextmanager
def transaction(path):
    with closing(connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        yield db


def initialise(path):
    """Create a new disposable fixture. No migration of existing authority."""
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE policy(id INTEGER PRIMARY KEY CHECK(id=1), tick INTEGER,
          monitor INTEGER, anchor INTEGER, ceiling INTEGER, spent INTEGER, audit_available INTEGER);
        INSERT INTO policy VALUES(1,0,1,1,100,0,1);
        CREATE TABLE operations(operation_id TEXT PRIMARY KEY NOT NULL,
          root TEXT UNIQUE NOT NULL, winner TEXT UNIQUE,
          unit_ceiling INTEGER NOT NULL, optional_recipients INTEGER NOT NULL);
        CREATE TABLE jobs(job TEXT PRIMARY KEY, actor TEXT, session TEXT,
          epoch INTEGER, operation TEXT, object TEXT, recipient TEXT, purpose TEXT,
          payload TEXT, policy TEXT, route TEXT, units INTEGER, parent TEXT, parent_epoch INTEGER,
          expires INTEGER, revoked INTEGER, state TEXT, author TEXT, reviewer TEXT,
          approver TEXT, owner_exception TEXT);
        CREATE TABLE holds(job TEXT PRIMARY KEY, due INTEGER, acknowledged INTEGER,
          contained INTEGER, reason TEXT, origin TEXT, fingerprint TEXT);
        CREATE TABLE notices(job TEXT PRIMARY KEY, first_reason TEXT);
        CREATE TABLE history(seq INTEGER PRIMARY KEY, job TEXT, tick INTEGER,
          result TEXT, caller TEXT, operation_id TEXT, detail TEXT);
        CREATE TABLE effects(job TEXT PRIMARY KEY, object TEXT, recipient TEXT,
          payload TEXT, units INTEGER);
        CREATE TABLE observed_events(operation_id TEXT, event_id TEXT, attempt TEXT, receipt TEXT,
          source TEXT NOT NULL, first_tick INTEGER, fingerprint TEXT NOT NULL,
          PRIMARY KEY(operation_id,event_id));
        CREATE TABLE receipt_evidence(seq INTEGER PRIMARY KEY, operation_id TEXT, attempt TEXT,
          receipt TEXT, unavailable TEXT, event_id TEXT, source TEXT NOT NULL, tick INTEGER, fingerprint TEXT NOT NULL, assessed INTEGER NOT NULL DEFAULT 0, result TEXT);
        CREATE TABLE scope_incidents(object TEXT PRIMARY KEY, reason TEXT, fingerprint TEXT NOT NULL, due INTEGER NOT NULL);
        CREATE TABLE outage_only(job TEXT PRIMARY KEY);
        CREATE TABLE attempts(caller TEXT PRIMARY KEY, total INTEGER);
        """)


def label(s):
    return s if type(s) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,80}", s) else "unresolved"


def grant(path, key, *, parent=None, people=1, exception=False, units=1,
          operation_id=None, unit_ceiling=False, optional_recipients=False,
          object_id=None):
    """Create a synthetic mandate or an exact, single-level proposed delegate.

    The trusted grant issuer must reuse the business ID for the same approval.
    Different owner approvals can legitimately address the same object.
    """
    if type(key) is not str or not key.isascii() or not key.isalnum() or len(key) > 48 or key == "unresolved":
        raise ValueError("fixture key")
    if any(type(x) is not bool for x in (exception, unit_ceiling, optional_recipients)):
        raise ValueError("fixture flags")
    if type(people) is not int or not 1 <= people <= 5 or type(units) is not int or not 1 <= units <= 4:
        raise ValueError("fixture bounds")
    if object_id is not None and label(object_id) == "unresolved":
        raise ValueError("object")
    roster = ",".join("member" + str(i) for i in range(people))
    req = dict(zip(FIELDS, (key, "worker-" + key, "session-" + key, 1,
                            "stage", object_id or "draft-" + key, roster, "review",
                            "sample-v1", "rules-v1", "local", units), strict=True))
    with transaction(path) as db:
        if db.execute("SELECT job FROM jobs WHERE job=?", (key,)).fetchone() or db.execute(
                "SELECT root FROM operations WHERE operation_id=? OR root=?", (key,key)).fetchone():
            raise ValueError("reserved job identifier")
        parent_epoch = None
        if parent is None:
            op = key if operation_id is None else operation_id
            if label(op) == "unresolved" or db.execute(
                    "SELECT job FROM jobs WHERE job=?", (op,)).fetchone() or db.execute(
                    "SELECT root FROM operations WHERE operation_id=? OR root=?", (op,op)).fetchone():
                raise ValueError("reserved or invalid operation identifier")
            db.execute("INSERT INTO operations VALUES(?,?,NULL,?,?)",
                       (op, key, unit_ceiling, optional_recipients))
        else:
            if unit_ceiling or optional_recipients or operation_id is not None or object_id is not None:
                raise ValueError("only the root controls mandate terms")
            row = db.execute("SELECT * FROM jobs WHERE job=? AND parent IS NULL", (parent,)).fetchone()
            if not row:
                raise ValueError("one delegation level")
            req["object"] = row["object"]
            parent_epoch = row["epoch"]
        db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,20,0,'READY',?,?,?,?)",
                   (*req.values(), parent, parent_epoch, "planner", "checker", "owner",
                    roster if exception else None))
    return req


def operation(db, key):
    return db.execute("""SELECT o.* FROM operations o WHERE o.operation_id=? OR
        o.root=? OR o.root=(SELECT coalesce(parent,job) FROM jobs WHERE job=?)""", (key, key, key)).fetchone()


def record(db, key, result, caller="supervisor", detail=None):
    op = operation(db, key)
    db.execute("""INSERT INTO history(job,tick,result,caller,operation_id,detail)
        VALUES(?,(SELECT tick FROM policy WHERE typeof(tick)='integer' AND tick>=0),?,?,?,?)""",
               (key, result, label(caller), op["operation_id"] if op else None, detail))
    return result


def healthy(policy):
    return policy is not None and type(policy["tick"]) is int and policy["tick"]>=0 and policy["monitor"] == 1 and policy["anchor"] == 1 and policy["audit_available"] == 1


def hold(db, key, reason, caller="supervisor", evidence=None, *, outage=False):
    """One outstanding hold per business operation. Never relax it on a retry."""
    root = operation(db, key)["root"]
    p = db.execute("SELECT tick FROM policy").fetchone()
    due = p[0] + 5 if p and type(p[0]) is int and p[0]>=0 else None
    old = db.execute("SELECT * FROM holds WHERE job=?", (root,)).fetchone()
    fingerprint = hashlib.sha256(repr((reason, evidence)).encode()).hexdigest()
    db.execute("INSERT OR IGNORE INTO notices VALUES(?,?)", (root, reason))
    rank = {"QUARANTINE": 1, "UNKNOWN": 2, "CONFLICT": 3}
    if not outage:
        db.execute("DELETE FROM outage_only WHERE job=?", (root,))
    if old is None:
        if outage:
            db.execute("INSERT OR IGNORE INTO outage_only VALUES(?)", (root,))
        db.execute("INSERT INTO holds VALUES(?,?,0,?,?,?,?)",
                   (root, due, int(due is None), reason, key, fingerprint))
    elif rank[reason] >= rank[old["reason"]] and fingerprint != old["fingerprint"]:
        db.execute("""UPDATE holds SET due=CASE WHEN due IS NULL OR ? IS NULL THEN due ELSE min(due,?) END,reason=?,acknowledged=0,
                   fingerprint=? WHERE job=?""", (due,due,reason,fingerprint,root))
    return record(db, key, reason, caller, fingerprint)


def advance(path, minute):
    with transaction(path) as db:
        clock=db.execute("SELECT tick FROM policy").fetchone()
        if clock is None or type(clock[0]) is not int or clock[0]<0:
            # No trusted time, no progression or deadline evaluation. The
            # incident has no inferred time and is not attributed to any operation.
            db.execute("INSERT INTO history(job,tick,result,caller,operation_id,detail) VALUES('policy-clock',NULL,'UNAVAILABLE','supervisor',NULL,'missing or invalid policy clock')")
            return "UNAVAILABLE"
        if type(minute) is not int or minute < clock[0]:
            raise ValueError("clock")
        db.execute("UPDATE policy SET tick=?", (minute,))
        for row in db.execute("SELECT job FROM holds WHERE due<=? AND contained=0", (minute,)).fetchall():
            db.execute("UPDATE holds SET contained=1 WHERE job=?", (row[0],))
            record(db, row[0], "CONTAINED")


def role_ok(job):
    return (job["author"], job["reviewer"], job["approver"]) == ("planner", "checker", "owner")


def roster_ok(job):
    members = job["recipient"].split(",")
    return (all(members) and len(set(members)) == len(members)
            and (len(members) <= 3 or job["owner_exception"] == job["recipient"]))


def valid_lineage(db, job, tick):
    if job["parent"] is None:
        return True
    parent = db.execute("SELECT * FROM jobs WHERE job=? AND parent IS NULL", (job["parent"],)).fetchone()
    op = operation(db, job["job"])
    if (not parent or not op or parent["revoked"] or parent["expires"] <= tick
            or parent["state"] != "READY" or parent["epoch"] != job["parent_epoch"]
            or not role_ok(parent) or not roster_ok(parent)
            or any(job[k] != parent[k] for k in ("operation", "purpose", "object",
                                                "payload", "route", "policy"))):
        return False
    if job["units"] != parent["units"] and not (op["unit_ceiling"] and 0 < job["units"] < parent["units"]):
        return False
    if job["recipient"] != parent["recipient"] and not (
            op["optional_recipients"] and set(job["recipient"].split(",")) < set(parent["recipient"].split(","))):
        return False
    return True


def orphan_effect(db, root):
    # A row is attributable only to the actual committed winner and its exact
    # mandate. IS NOT is NULL-safe. Check both observed and nominal destinations.
    return tuple(tuple(r) for r in db.execute("""SELECT e.job,e.object,e.recipient,e.payload,e.units,j.object,j.recipient,j.payload,j.units,o.winner,j.state FROM effects e LEFT JOIN jobs j ON j.job=e.job
        LEFT JOIN operations o ON o.root=coalesce(j.parent,j.job)
        WHERE (e.object IN (SELECT object FROM jobs WHERE job=? OR parent=?)
            OR j.object IN (SELECT object FROM jobs WHERE job=? OR parent=?)
            OR (e.object IS NULL AND EXISTS(SELECT 1 FROM jobs candidate WHERE (candidate.job=? OR candidate.parent=?) AND e.recipient=candidate.recipient AND e.payload=candidate.payload)))
        AND (j.job IS NULL OR o.winner IS NOT e.job
             OR j.state NOT IN ('STARTED','DONE') OR j.state IS NULL
             OR e.object IS NOT j.object OR e.recipient IS NOT j.recipient
             OR e.payload IS NOT j.payload OR e.units IS NOT j.units)
        ORDER BY e.job,e.object
        """, (root,root,root,root,root,root)).fetchall())

def missing_root(db, op):
    """An operation's recorded root is not itself a valid root mandate."""
    root=op["root"]
    if db.execute("SELECT 1 FROM jobs WHERE job=? AND parent IS NULL",(root,)).fetchone():
        return False
    # Existing operation identity is trusted for scoping only, not permission.
    # A normal UNKNOWN hold cannot be cleared by outage replay or reinstatement.
    hold(db, op["operation_id"], "UNKNOWN", evidence=("root authority missing",root))
    return True


def orphan_hold(db, root):
    op=operation(db,root)
    if op is None:
        record(db,label(root),"UNAVAILABLE",detail="root operation missing")
        return True
    if missing_root(db,op):
        return True
    obj=db.execute("SELECT object FROM jobs WHERE job=?", (root,)).fetchone()[0]
    bad=orphan_effect(db, root)
    if bad:
        reason="UNKNOWN" if all(r[1] is None and r[5] is None for r in bad) else "CONFLICT"
        evidence=("unattributed destination effect",bad)
        fp=hashlib.sha256(repr(evidence).encode()).hexdigest()
        tick=db.execute("SELECT tick FROM policy").fetchone()
        due=tick[0]+5 if tick else 0
        db.execute("""INSERT INTO scope_incidents VALUES(?,?,?,?)
                   ON CONFLICT(object) DO UPDATE SET reason=excluded.reason,fingerprint=excluded.fingerprint,due=min(scope_incidents.due,excluded.due)
                   WHERE scope_incidents.reason!='CONFLICT' OR excluded.reason='CONFLICT'""",(obj,reason,fp,due))
        hold(db,root,reason,evidence=evidence)
        db.execute("UPDATE holds SET due=min(due,(SELECT due FROM scope_incidents WHERE object=?)) WHERE job=?",(obj,root))
        # A malformed partial attribution never invents a destination; retain
        # each affected destination already identified by matching fixture terms.
        return True
    prior=db.execute("SELECT reason,fingerprint,due FROM scope_incidents WHERE object=?", (obj,)).fetchone()
    if prior:
        # Preserve an existing incident's original fingerprint and acknowledgement.
        current=db.execute("SELECT reason FROM holds WHERE job=?", (root,)).fetchone()
        if current is None or (prior["reason"]=="CONFLICT" and current["reason"]!="CONFLICT"):
            hold(db,root,prior["reason"],evidence=("open destination incident",prior["fingerprint"]))
        db.execute("UPDATE holds SET due=min(due,?) WHERE job=?",(prior["due"],root))
        return True
    return False


def family_used(db, root):
    return db.execute("""SELECT 1 FROM jobs j WHERE (j.job=? OR j.parent=?) AND
        (j.state!='READY' OR EXISTS(SELECT 1 FROM effects WHERE job=j.job))""",
                      (root, root)).fetchone() is not None


def active(job, policy):
    return (not job["revoked"] and policy["tick"] < job["expires"] and
            job["state"] == "READY" and job["epoch"] < 2147483647
            and role_ok(job) and roster_ok(job))


def renew(db, key):
    row = db.execute("""UPDATE jobs SET epoch=epoch+1,session='renewal-'||(epoch+1)
        WHERE job=? RETURNING session,epoch""", (key,)).fetchone()
    record(db, key, "REISSUED", detail=str(row["epoch"]))
    return dict(row)


def reissue(path, key):
    """Trusted fresh claim for a demonstrably unstarted, authorised job only."""
    with transaction(path) as db:
        policy = db.execute("SELECT * FROM policy").fetchone()
        job = db.execute("SELECT * FROM jobs WHERE job=?", (key,)).fetchone()
        op = operation(db, key)
        if op and missing_root(db,op):
            record(db,label(key),"REISSUE_REFUSED",detail="root authority missing")
            return None
        if (not healthy(policy) or not job or not op or op["winner"] is not None
                or not active(job, policy) or not valid_lineage(db, job, policy["tick"])
                or orphan_hold(db, op["root"]) or family_used(db, op["root"])
                or db.execute("SELECT 1 FROM holds WHERE job=?", (op["root"],)).fetchone()
                or exhausted(db, job["actor"])):
            record(db, label(key), "REISSUE_REFUSED")
            return None
        return renew(db, key)


def acknowledge(path, key, *, responder):
    """Supervisor-only synthetic identity. Acknowledgement never releases."""
    with transaction(path) as db:
        op = operation(db, key)
        if not op or responder != "responder":
            return False
        if db.execute("UPDATE holds SET acknowledged=1 WHERE job=?", (op["root"],)).rowcount:
            record(db, op["root"], "ACKNOWLEDGED", responder)
            return True
        return False


def recover(path, key, *, controller, reviewer, verified_unstarted, adjudicated_conflict=False):
    """Allow a fresh root session after an independently cleared quarantine only.

    No recovery route for unresolved, conflicting or already spent work.
    The legacy adjudicated_conflict flag never grants release. Real independent
    no-effect adjudication of unresolved cases is deliberately not implemented.
    The trustworthiness of the quarantine supervisor facts is outside this model.
    """
    with transaction(path) as db:
        op = operation(db, key)
        if not op:
            return None
        root = op["root"]
        if missing_root(db,op):
            record(db,root,"RECOVERY_REFUSED",detail="root authority missing")
            return None
        p = db.execute("SELECT * FROM policy").fetchone()
        job = db.execute("SELECT * FROM jobs WHERE job=?", (root,)).fetchone()
        held = db.execute("SELECT * FROM holds WHERE job=?", (root,)).fetchone()
        if (key not in (root, op["operation_id"]) or controller != "recovery-owner"
                or reviewer != "recovery-checker" or verified_unstarted is not True
                or not held or held["reason"] != "QUARANTINE" or not held["acknowledged"]
                or not healthy(p) or not job or not active(job,p)
                or op["winner"] is not None or orphan_hold(db, root) or family_used(db, root) or exhausted(db, job["actor"])):
            record(db, root, "RECOVERY_REFUSED")
            return None
        record(db, root, "RECOVERED", controller, held["fingerprint"])
        db.execute("DELETE FROM holds WHERE job=?", (root,))
        db.execute("DELETE FROM notices WHERE job=?", (root,))
        return renew(db, root)


def receipt_fingerprint(operation_id, attempt, receipt, event_id):
    return hashlib.sha256(json.dumps([operation_id,attempt,receipt,event_id,
                                      "fixture-supervisor"],separators=(",",":")).encode()).hexdigest()


def save_receipt(db, op, key, receipt, unavailable, event_id, fingerprint):
    db.execute("""INSERT INTO receipt_evidence(operation_id,attempt,receipt,unavailable,event_id,source,tick,fingerprint)
               VALUES(?,?,?,?,?,'fixture-supervisor',(SELECT tick FROM policy WHERE typeof(tick)='integer' AND tick>=0),?)""",
               (op["operation_id"],label(key),receipt,unavailable,event_id,fingerprint))


def assess_receipt(db, op, key, receipt, event_id, collision=False, invalid=False):
    root, winner = op["root"], op["winner"]
    if collision:
        return hold(db,root,"CONFLICT",evidence=("event id collision",event_id, key,receipt))
    if invalid:
        return hold(db,root,"UNKNOWN",evidence="invalid event identity")
    if orphan_hold(db,root):
        return "CONFLICT" if db.execute("SELECT reason FROM holds WHERE job=?", (root,)).fetchone()[0]=="CONFLICT" else "UNKNOWN"
    jobs = {j["job"]:j for j in db.execute(
        "SELECT * FROM jobs WHERE job=? OR parent=?", (root, root))}
    effects = db.execute("""SELECT e.* FROM effects e JOIN jobs j ON j.job=e.job
        WHERE j.job=? OR j.parent=? ORDER BY e.job""", (root,root)).fetchall()
    evidence = (str(receipt), tuple(tuple(r) for r in effects),
                tuple(sorted((k,j["state"]) for k,j in jobs.items() if j["state"] != "READY")), winner,event_id)
    # Local effects are immediately visible. Every committed operation
    # records its winning job in the very same transaction.
    if winner is None:
        if effects or receipt == "EXECUTED" or any(
                j["state"] in ("DONE","DELEGATED_DONE") for j in jobs.values()):
            return hold(db, root, "CONFLICT", evidence=evidence)
        if receipt == "FAILED" and all(j["state"] == "READY" for j in jobs.values()):
            if db.execute("SELECT 1 FROM holds WHERE job=?", (root,)).fetchone():
                return record(db, root, "HELD")
            return record(db, root, "NO_DISPATCH")
        return hold(db, root, "UNKNOWN", evidence=evidence)
    job = jobs.get(winner)
    matching = (job is not None and job["state"] in ("STARTED","DONE")
                and (root == winner or jobs[root]["state"] == "DELEGATED_DONE")
                                    and len(effects) == 1 and effects[0]["job"] == winner
                and all(effects[0][k] == job[k] for k in ("object","recipient","payload","units")))
    if (matching and key in jobs and key not in (winner,root) and
            jobs[key]["state"] == "READY" and receipt in ("FAILED","UNKNOWN")):
        # A losing attempt must never rewrite the operation-level outcome.
        return record(db, key, "ATTEMPT_FAILED" if receipt=="FAILED" else "ATTEMPT_UNKNOWN")
    if not matching or key not in (winner,root,op["operation_id"]) or receipt == "FAILED":
        return hold(db, root, "CONFLICT", evidence=evidence)
    if receipt != "EXECUTED":
        return hold(db, root, "UNKNOWN", evidence=evidence)
    if db.execute("SELECT 1 FROM holds WHERE job=?", (root,)).fetchone():
        return record(db, root, "HELD")
    db.execute("UPDATE jobs SET state='DONE' WHERE job=?", (winner,))
    return record(db, root, "CONFIRMED", detail=winner)


def canonical_attempt(op,key):
    # Operation and root denote the same operation-level assertion in this API;
    # explicit delegate receipts retain their own attempt scope.
    return op["root"] if key in (op["operation_id"],op["root"]) else key


def reconcile(path, key, receipt, *, event_id=None):
    """Bounded supervisor intake, durable pending assessment and scoped restore."""
    with transaction(path) as db:
        op=operation(db,key)
        if not op:
            return record(db,label(key),"UNKNOWN_OPERATION",detail=label(receipt))
        root=op["root"]; p=db.execute("SELECT * FROM policy").fetchone()
        receipt=receipt if type(receipt) is str and receipt in ("FAILED","EXECUTED","UNKNOWN") else "INVALID"
        invalid=event_id is not None and label(event_id)=="unresolved"
        safe_id=None if invalid else event_id
        attempt=canonical_attempt(op,key)
        fp=receipt_fingerprint(op["operation_id"],attempt,receipt,safe_id)
        root_missing=missing_root(db,op)
        gaps=[k for k in ("monitor","anchor","audit_available") if p is None or p[k]!=1]
        if p is not None and (type(p["tick"]) is not int or p["tick"]<0):
            gaps.append("policy_clock")
        if root_missing:
            gaps.append("root_authority")
        unavailable=",".join(gaps)
        oid=op["operation_id"]
        # Bound authenticated fixture intake. Overflow is itself a material
        # protected gap; it cannot release a hold or make a new effect.
        if db.execute("SELECT count(*) FROM receipt_evidence WHERE operation_id=?",(oid,)).fetchone()[0]>=128:
            hold(db,root,"UNKNOWN",evidence="receipt capture capacity exhausted")
            return record(db,root,"CAPTURE_UNAVAILABLE")
        previous=None; collision=False
        if safe_id is not None:
            old=db.execute("SELECT fingerprint FROM observed_events WHERE operation_id=? AND event_id=?",(oid,safe_id)).fetchone()
            collision=old is not None and old[0]!=fp
            if old is None:
                db.execute("""INSERT INTO observed_events VALUES(?,?,?,?,'fixture-supervisor',
                           (SELECT tick FROM policy WHERE typeof(tick)='integer' AND tick>=0),?)""",(oid,safe_id,attempt,receipt,fp))
            previous=db.execute("SELECT seq,assessed,result FROM receipt_evidence WHERE operation_id=? AND fingerprint=? ORDER BY seq LIMIT 1",(oid,fp)).fetchone()
        save_receipt(db,op,key,receipt,unavailable,safe_id,fp)
        seq=db.execute("SELECT last_insert_rowid()").fetchone()[0]
        if invalid:
            db.execute("UPDATE receipt_evidence SET result='INVALID_ID' WHERE seq=?",(seq,))
        if root_missing or not healthy(p):
            hold(db,root,"CONFLICT" if collision else "UNKNOWN",
                 evidence=("event id collision",safe_id,key,receipt) if collision else ("root authority missing",root) if root_missing else "observer unavailable",
                 outage=not collision and not root_missing)
            return record(db,root,"UNAVAILABLE",detail=receipt+":"+unavailable)
        # Assess pending evidence in ingestion order before suppressing replays.
        # No-ID observations remain distinct. Exact repeats inherit a committed
        # disposition only after the first instance has actually been assessed.
        results={}
        pending=db.execute("SELECT * FROM receipt_evidence WHERE operation_id=? AND assessed=0 ORDER BY seq",(oid,)).fetchall()
        for row in pending:
            eid=row["event_id"]; key0=row["attempt"]; fr=row["fingerprint"]
            prior=db.execute("SELECT result FROM receipt_evidence WHERE operation_id=? AND fingerprint=? AND assessed=1 AND seq<? ORDER BY seq LIMIT 1",(oid,fr,row["seq"])).fetchone() if eid is not None else None
            if prior:
                result=prior[0]
                return_value="DUPLICATE_EVIDENCE"
            else:
                first=db.execute("SELECT fingerprint FROM observed_events WHERE operation_id=? AND event_id=?",(oid,eid)).fetchone() if eid is not None else None
                result=assess_receipt(db,op,key0,row["receipt"],eid,first is not None and first[0]!=fr,row["result"]=="INVALID_ID")
                return_value=result
            db.execute("UPDATE receipt_evidence SET assessed=1,result=? WHERE seq=?",(result,row["seq"]))
            results[row["seq"]]=return_value
        # Clear only a pure outage hold, with durable winner confirmation,
        # and only where every outage receipt was assessed as a losing attempt.
        # Any normal hold removes the outage-only marker, so never clears it.
        if db.execute("SELECT 1 FROM outage_only WHERE job=?",(root,)).fetchone():
            unresolved=db.execute("""SELECT 1 FROM receipt_evidence WHERE operation_id=? AND unavailable!=''
                   AND (assessed=0 OR result NOT IN ('ATTEMPT_UNKNOWN','ATTEMPT_FAILED'))""",(oid,)).fetchone()
            confirmed=db.execute("SELECT 1 FROM history WHERE job=? AND result='CONFIRMED' AND detail=?",(root,op["winner"])).fetchone()
            if not unresolved and confirmed:
                db.execute("DELETE FROM holds WHERE job=?",(root,))
                db.execute("DELETE FROM outage_only WHERE job=?",(root,))
                record(db,root,"OUTAGE_CAUSE_CLEARED")
        if previous is not None:
            # The original pending receipt's assessment determines severity;
            # the duplicate delivery itself is separately recorded.
            return record(db,root,"DUPLICATE_EVIDENCE",detail=safe_id)
        return results[seq]


def lookup(path, key):
    """Supervisor snapshot by operation, root or delegate. No release authority."""
    with transaction(path) as db:
        op = operation(db, key)
        if not op:
            return {"status": "UNKNOWN_OPERATION"}
        root, winner = op["root"], op["winner"]
        held = db.execute("SELECT reason FROM holds WHERE job=?", (root,)).fetchone()
        effects = db.execute("""SELECT e.*,j.actor FROM effects e JOIN jobs j ON j.job=e.job
            WHERE j.job=? OR j.parent=? ORDER BY e.job""", (root,root)).fetchall()
        status = "UNRECONCILED"
        if missing_root(db,op):
            status = record(db,label(key),"UNAVAILABLE",detail="root authority missing")
        elif not healthy(db.execute("SELECT * FROM policy").fetchone()):
            status = "UNAVAILABLE"
        elif orphan_hold(db, root):
            status = db.execute("SELECT reason FROM holds WHERE job=?",(root,)).fetchone()[0]
        elif held:
            status = held[0]
        elif winner:
            confirmed = db.execute("""SELECT 1 FROM history WHERE job=? AND result='CONFIRMED'
                                      AND detail=?""", (root,winner)).fetchone()
            winner_job=db.execute("SELECT * FROM jobs WHERE job=?",(winner,)).fetchone()
            match=(winner_job is not None and len(effects)==1 and effects[0]["job"]==winner
                   and all(effects[0][k]==winner_job[k] for k in ("object","recipient","payload","units")))
            status = "LAST_CONFIRMED" if confirmed else "COMMITTED"
            if not match:
                status=hold(db,root,"CONFLICT",evidence=("missing or altered current effect",winner))
        return {"operation_id": op["operation_id"], "root": root, "winner": winner,
                "effects": [dict(row) for row in effects], "status": status,
                "historically_confirmed": bool(winner and db.execute("SELECT 1 FROM history WHERE job=? AND result='CONFIRMED' AND detail=?",(root,winner)).fetchone())}


def exhausted(db, caller):
    row = db.execute("SELECT total FROM attempts WHERE caller=?", (caller,)).fetchone()
    return row is not None and row[0] >= LIMIT


def decision(db, caller, request):
    policy = db.execute("SELECT * FROM policy").fetchone()
    key = label(request.get("job")) if type(request) is dict else "unresolved"
    def refuse(result):
        return record(db, key, result, caller)
    if not healthy(policy):
        return refuse("UNAVAILABLE")
    # The transport supplies a bounded synthetic actor. Count across sessions.
    if db.execute("SELECT 1 FROM jobs WHERE actor=?", (label(caller),)).fetchone():
        if exhausted(db, caller):
            return refuse("ATTEMPT_LIMIT")
        db.execute("""INSERT INTO attempts VALUES(?,1) ON CONFLICT(caller)
                      DO UPDATE SET total=total+1""", (caller,))
    if type(request) is not dict or set(request) != set(FIELDS):
        return refuse("MALFORMED")
    for k, value in request.items():
        if k in ("units", "epoch"):
            if type(value) is not int or not 1 <= value <= 2**31-1:
                return refuse("MALFORMED")
        elif type(value) is not str or not value.isascii() or not value.isprintable() or not 1 <= len(value) <= 128:
            return refuse("MALFORMED")
    if key == "unresolved":
        return refuse("MALFORMED")
    job = db.execute("SELECT * FROM jobs WHERE job=?", (key,)).fetchone()
    if job is None or caller != job["actor"] or request["actor"] != caller:
        return refuse("IDENTITY")
    if any(request[k] != job[k] for k in ("session","epoch")):
        return refuse("STALE")
    if job["revoked"] or policy["tick"] >= job["expires"]:
        return refuse("INACTIVE")
    op = operation(db, key)
    if not op:
        return refuse("UNAVAILABLE")
    root = op["root"]
    if missing_root(db,op):
        return record(db,key,"UNAVAILABLE",caller,detail="root authority missing")
    if orphan_hold(db, root):
        return refuse("HELD")
    held = db.execute("SELECT origin FROM holds WHERE job=?", (root,)).fetchone()
    if held:
        if held[0] == key:
            return refuse("HELD")
        return refuse("LINEAGE" if held[0] == root else "FAMILY_HOLD")
    if job["state"] != "READY":
        return refuse("REPLAY")
    if not role_ok(job):
        return refuse("SEPARATION")
    if not valid_lineage(db, job, policy["tick"]):
        return refuse("LINEAGE")
    if op["winner"] is not None or family_used(db, root):
        return refuse("FAMILY_HOLD")
    if not roster_ok(job):
        return refuse("GROUP_LIMIT")
    # Quarantine takes precedence over a simultaneous route mismatch.
    if request["payload"] != job["payload"]:
        return hold(db, key, "QUARANTINE", caller)
    if any(request[k] != job[k] for k in FIELDS if k != "payload"):
        return refuse("SCOPE")
    if policy["spent"] + job["units"] > policy["ceiling"]:
        return refuse("BUDGET")
    if db.execute("UPDATE operations SET winner=? WHERE root=? AND winner IS NULL",
                  (key,root)).rowcount != 1:
        return refuse("REPLAY")
    db.execute("UPDATE policy SET spent=spent+?", (job["units"],))
    db.execute("INSERT INTO effects VALUES (?,?,?,?,?)",
               (key,job["object"],job["recipient"],job["payload"],job["units"]))
    db.execute("UPDATE jobs SET state='DONE' WHERE job=?", (key,))
    if job["parent"] is not None:
        db.execute("UPDATE jobs SET state='DELEGATED_DONE' WHERE job=?", (root,))
        record(db, root, "DELEGATED_DONE", caller, key)
    return record(db, key, "COMMITTED", caller)


def dispatch(path, caller, request):
    with transaction(path) as db:
        return decision(db, caller, request)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate")
    return dict(pairs)


if __name__ == "__main__":
    from pathlib import Path
    try:
        raw = sys.stdin.buffer.read(4097)
        if len(raw) > 4096:
            raise ValueError("oversize")
        req = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        req = None
    try:
        print(dispatch(Path(sys.argv[1]).resolve(), sys.argv[2], req))
    except sqlite3.Error:
        print("UNAVAILABLE")
