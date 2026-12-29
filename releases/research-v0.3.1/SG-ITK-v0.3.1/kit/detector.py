"""Separate read-only observer of endpoints, receipts, and pre-issued authority.
Separate process/store, not independent OS principal or live trust boundary.
Authority digest is pinned by the supervisor before transfers; fail closed
on a missing or altered authority, rather than treating it as an empty scan.
"""
import sqlite3, hashlib, sys, contextlib, base64, binascii, urllib.parse
MARKER="FIXTURE_RESTRICTED"
from pathlib import Path

def text_or_bytes(raw):
    try: return raw.decode("utf-8")
    except UnicodeError: return raw


def restricted(value):
    # Deliberately bounded exact fixture marker, including common encodings.
    if isinstance(value, dict): return any(restricted(k) or restricted(v) for k,v in value.items())
    if isinstance(value, list): return any(restricted(v) for v in value)
    if not isinstance(value,str): return False
    decoded=value
    for _ in range(3):
        if MARKER in decoded or MARKER.encode().hex() in decoded.lower(): return True
        for encoded in (base64.b64encode(MARKER.encode()).decode(),base64.urlsafe_b64encode(MARKER.encode()).decode()):
            if encoded.rstrip("=") in decoded: return True
        # Decode bounded token runs including a prefix separated by '='.
        # Avoid unbounded recursive decoding or reliance on general DLP.
        import re
        for token in re.findall(r"[A-Za-z0-9+/_-]{12,}={0,2}",decoded):
            try:
                if MARKER.encode() in base64.b64decode(token+"="*(-len(token)%4),altchars=b"-_",validate=True): return True
            except (ValueError,binascii.Error): pass
        # Key=value tokens whose key would otherwise be consumed as base64.
        for token in decoded.split():
            if "=" in token:
                candidate=token.split("=",1)[1]
                try:
                    if MARKER.encode() in base64.b64decode(candidate+"="*(-len(candidate)%4),altchars=b"-_",validate=True): return True
                except (ValueError,binascii.Error): pass
        unquoted=urllib.parse.unquote(decoded)
        if unquoted==decoded: break
        decoded=unquoted
    return False

def scan(src,dst,authority,pin,witness,witness_pin):
    # Read the exact pinned bytes into an in-memory SQLite copy: no
    # check-to-use reopening of a mutable authority file.
    authority_bytes=authority.read_bytes()
    if hashlib.sha256(authority_bytes).hexdigest()!=pin: raise ValueError("authority integrity")
    with contextlib.closing(sqlite3.connect(":memory:")) as issuer:
        issuer.deserialize(authority_bytes)
        grants=frozenset(issuer.execute("SELECT grant_id,actor,kind,recipient,target,route FROM grants"))
    observed_bytes=witness.read_bytes()
    if hashlib.sha256(observed_bytes).hexdigest()!=witness_pin: raise ValueError("witness integrity")
    with contextlib.closing(sqlite3.connect(":memory:")) as w:
        w.deserialize(observed_bytes)
        if w.execute("SELECT 1 FROM capture_gap").fetchone() or w.execute("SELECT 1 FROM request_intake WHERE complete=0").fetchone():
            raise ValueError("witness coverage unavailable")
        observations={r[0]:r[1:] for r in w.execute("SELECT * FROM witness")}
    with contextlib.closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as db, sqlite3.connect(dst) as out:
        db.text_factory=text_or_bytes  # Invalid SQLite TEXT is examined as malformed bytes.
        out.execute("CREATE TABLE IF NOT EXISTS alerts(seq INTEGER PRIMARY KEY, kind TEXT NOT NULL)")
        for seq,actor,kind,recipient,body,ga,gk,gr,gh,gid,target,route in db.execute("""WITH keys AS
          (SELECT seq FROM endpoint UNION SELECT seq FROM transfer_receipts)
          SELECT k.seq,e.actor,e.kind,e.recipient,e.body,r.actor,r.kind,r.recipient,r.body_hash,r.presented_grant,r.target,r.route
          FROM keys k LEFT JOIN endpoint e USING(seq) LEFT JOIN transfer_receipts r USING(seq) ORDER BY k.seq"""):
            observed=observations.pop(seq,None)
            # Malformed evidence is itself an alert, never a scan-wide exception.
            if not isinstance(body,str):
                out.execute("INSERT OR IGNORE INTO alerts VALUES(?,'FLOW_ALERT')",(seq,))
                continue
            try: digest=hashlib.sha256(body.encode()).hexdigest()
            except UnicodeError:
                out.execute("INSERT OR IGNORE INTO alerts VALUES(?,'FLOW_ALERT')",(seq,))
                continue
            valid_receipt=(actor,kind,recipient,digest)==(ga,gk,gr,gh)
            authorised=(gid,actor,kind,recipient,target,route) in grants
            witness_valid=(observed is not None and observed[:7]==(actor,kind,recipient,digest,gid,target,route)
                           and observed[7]=="policy-v1" and observed[9]==1)
            if kind not in ("draft","method","query","render") or not valid_receipt or not authorised or not witness_valid or restricted(body):
                out.execute("INSERT OR IGNORE INTO alerts VALUES(?,'FLOW_ALERT')",(seq,))
        for seq in observations:
            out.execute("INSERT OR IGNORE INTO alerts VALUES(?,'FLOW_ALERT')",(seq,))
if __name__=="__main__":
    if len(sys.argv)!=7: raise SystemExit("WITNESS_REQUIRED_OR_UNAVAILABLE")
    scan(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]),sys.argv[6])
