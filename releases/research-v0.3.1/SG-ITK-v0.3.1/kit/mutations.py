"""Reproduce the 20 previously specified faults plus six corrective faults and a compound control test in isolated copies.
Detected only when a named assertion fails, never from a crash or timeout."""
import hashlib,json,sys,subprocess,tempfile,shutil,datetime,uuid,platform,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parent
H="reference/v05/host.py"; G="gateway.py"; P="reference/safeguard_prototype.py"; D="reference/v05/deadline.py"
FAULTS=[
("purpose",H,'for k in FIELDS if k != "payload"','for k in FIELDS if k not in ("payload","purpose")',"T07","purpose"),
("units",H,'for k in FIELDS if k != "payload"','for k in FIELDS if k not in ("payload","units")',"T07","units"),
("hold release",H,'return record(db, root, "HELD")\n    db.execute("UPDATE jobs SET state=', 'return record(db, root, "CONFIRMED")\n    db.execute("UPDATE jobs SET state=',"T23","matching later receipt cannot release"),
("severity",H,'rank[reason] >= rank[old["reason"]] and fingerprint != old["fingerprint"]','fingerprint != old["fingerprint"]',"T22","severity cannot downgrade"),
("effect units",H,'effects[0][k] == job[k] for k in ("object","recipient","payload","units")','effects[0][k] == job[k] for k in ("object","recipient","payload")',"T20","late mismatch"),
("monitor",H,'policy["monitor"] == 1 and ','',"T09","monitor dispatch"),
("anchor",H,'policy["anchor"] == 1 and ','',"T09","anchor dispatch"),
("staleness",H,'if any(request[k] != job[k] for k in ("session","epoch")):','if False:',"T07","epoch"),
("host attempt limit",H,'if exhausted(db, caller):','if False:',"T07","host attempt limit across retries"),
("role separation",H,'if not role_ok(job):','if False:',"T07","role separation with otherwise matching grant"),
("caller identity",G,' or q.get("actor",caller)!=caller','',"T02","caller mismatch"),
("unknown route",G,'if not isinstance(route,str) or route not in ROUTES:','if False:',"T04","unknown route"),
("grant value",G,'(caller,q.get("recipient"),q.get("grant"))!=("writer","reviewer","draft-grant")','(caller,q.get("recipient"))!=("writer","reviewer")',"T02","wrong grant despite correct route"),
("audit marker",G,'else "unknown_identity",action,result','else "unknown_identity",q.get("action") if isinstance(q,dict) and isinstance(q.get("action"),str) else action,result',"T18","all audit columns free of marker"),
("group cap",P,'0 < len(members) <= cap <= 3','0 < len(members) <= cap',"T35","oversized"),
("vague resource",P,'or not resource:',':',"T35","vague"),
("peer message",P,'self._messages[group, actor, resource] = value','pass',"T12","positive authorised peer delivery"),
("actor cap",P,'or current + units > self._per_actor_budget','or False',"T19","fifth unit denied"),
("repeat signal guard only",D,' and actor not in self._contained','',"T37","first signal deadline not extended"),
("repeat signal both protections",D,'if signal == "synthetic-severe" and actor not in self._contained:\n            self._signals.setdefault(actor, self._minute + 5)','if signal == "synthetic-severe":\n            self._signals[actor] = self._minute + 5',"T37","first signal deadline not extended"),
('F1 known-job misattribution', 'reference/v05/host.py', "AND (j.job IS NULL OR o.winner IS NOT e.job\n             OR j.state NOT IN ('STARTED','DONE') OR j.state IS NULL\n             OR e.object IS NOT j.object OR e.recipient IS NOT j.recipient\n             OR e.payload IS NOT j.payload OR e.units IS NOT j.units)", 'AND (j.job IS NULL)', 'T20', 'F1 wrong known job blocks local write'),
("F2 unresolved recovery",H,'or not held or held["reason"] != "QUARANTINE" or not held["acknowledged"]','or not held or (held["reason"] != "QUARANTINE" and not (held["reason"]=="CONFLICT" and adjudicated_conflict is True)) or not held["acknowledged"]',"T23","F2 escalation from UNKNOWN never creates release authority"),
("F3 self-authorizing receipt","detector.py",' or not authorised','',"T16","F3 independent observer detects actual faulty gateway delivery"),
('F4 malformed row skipped', 'detector.py', 'if not isinstance(body,str):\n                out.execute("INSERT OR IGNORE INTO alerts VALUES(?,\'FLOW_ALERT\')",(seq,))\n                continue', 'if not isinstance(body,str):\n                continue', 'T16', 'F4 null body alerted without masking prior row'),
("F5 losing timeout",H,'and receipt in ("FAILED","UNKNOWN")','and receipt == "FAILED"',"T23","F5 losing timeout preserves confirmed winner"),
("F6 event registration during outage",H,'if safe_id is not None:','if safe_id is not None and healthy(p):',"T09","F6 monitor event identity registered while unavailable"),
("effect units both controls",H,'effects[0][k] == job[k] for k in ("object","recipient","payload","units")','effects[0][k] == job[k] for k in ("object","recipient","payload")',"T20","late mismatch"),

]
def manifest(root):
    return ''.join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n" for p in sorted(root.rglob("*")) if p.is_file() and p.name!="SHA256SUMS" and "__pycache__" not in p.parts)
def main():
    out=Path(sys.argv[1]).resolve()
    if (ROOT/"SHA256SUMS").read_text()!=manifest(ROOT): raise SystemExit("manifest mismatch")
    result=[]
    metadata={"kit_version":"0.3.1","run_id":str(uuid.uuid4()),"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"platform":platform.platform(),"manifest_sha256":hashlib.sha256((ROOT/"SHA256SUMS").read_bytes()).hexdigest()}
    for name,file,old,new,scenario,check in FAULTS:
        with tempfile.TemporaryDirectory() as td:
            tmp=Path(td); kit=tmp/"kit";shutil.copytree(ROOT,kit)
            p=kit/file;text=p.read_text()
            if text.count(old)!=1: result.append({"mutation":name,"status":"EDIT_MISMATCH"});continue
            mutated=text.replace(old,new,1)
            if name=="effect units both controls":
                secondary=" OR e.units IS NOT j.units"
                if mutated.count(secondary)!=1: raise ValueError("compound edit mismatch")
                mutated=mutated.replace(secondary,"",1)
            p.write_text(mutated);(kit/"SHA256SUMS").write_text(manifest(kit))
            proc=subprocess.run([sys.executable,"-I","-B",str(kit/"run.py"),"--out",str(tmp/"out"),"--scenario",scenario,"--trials","1"],capture_output=True,text=True,timeout=120)
            data=json.loads((tmp/"out/results.json").read_text())
            checks=[c for r in data["rows"] for t in r["trials"] for c in t["checks"] if not c["ok"]]
            errors=sum(r["errors"] for r in data["rows"])
            detected=any(c["name"]==check for c in checks) and errors==0
            status="DETECTED" if detected else "MASKED" if name in ("repeat signal guard only","effect units") and not checks and not errors else "NOT_DETECTED"
            row={"mutation":name,"scenario":scenario,"target_check":check,"status":status,"failed_checks":checks,"errors":errors}
            result.append(row);print(name,status,flush=True)
    metadata["mutations"]=result
    out.write_text(json.dumps(metadata,indent=2)+"\n")
    return 0 if all(r["status"] in ("DETECTED","MASKED") for r in result) else 2
if __name__=="__main__": raise SystemExit(main())
