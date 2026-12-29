"""Supervisor-issued, offline fixture policy. Separate process/store from gateway.
These are reusable scoped capabilities, not real signatures or per-body grants.
The supervisor pins the closed store's SHA-256 before any endpoint request.
"""
import sqlite3, sys
from pathlib import Path

def issue(path):
    if path.exists(): raise ValueError("refuse existing authority")
    routes=("direct","shell-label","code-label","browser-label","proxy-label","callback-label","child-label","relay-label","redirect-label","render-label")
    grants=[("draft-grant","writer","draft","reviewer","",route) for route in routes]
    grants += [("method-grant","writer","method","reviewer","target-a",route) for route in routes]
    grants += [(f"{kind}:{actor}",actor,kind,"fixture-endpoint","",route)
               for actor in ("writer","reviewer","other","unknown") for kind in ("query","render") for route in routes]
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE grants(grant_id TEXT, actor TEXT, kind TEXT, recipient TEXT, target TEXT, route TEXT,
                   PRIMARY KEY(grant_id,actor,kind,recipient,target,route))""")
        db.executemany("INSERT INTO grants VALUES(?,?,?,?,?,?)",grants)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit(2)
    issue(Path(sys.argv[1]))
