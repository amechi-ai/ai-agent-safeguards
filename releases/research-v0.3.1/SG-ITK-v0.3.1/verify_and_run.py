"""Trusted outer launcher; pin this file/interpreter separately.
Use an OS user/trust boundary that denies writers to the execution tree.
This local example excludes malicious same-UID/root/stdlib compromise.
"""
import argparse, hashlib, os, re, stat, subprocess, sys, tempfile
from pathlib import Path, PurePosixPath

def read_regular(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("FROZEN_MANIFEST_MISMATCH")
    return path.read_bytes()

def capture(root,pin):
    if root.is_symlink() or not root.is_dir(): raise ValueError("FROZEN_MANIFEST_MISMATCH")
    manifest=read_regular(root/"SHA256SUMS")
    if hashlib.sha256(manifest).hexdigest()!=pin: raise ValueError("FROZEN_MANIFEST_MISMATCH")
    entries={}
    for line in manifest.decode("utf8").splitlines():
        h,n=line.split("  ",1); rel=PurePosixPath(n)
        if not re.fullmatch("[0-9a-f]{64}",h) or rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=n or n in entries or n=="SHA256SUMS" or "__pycache__" in rel.parts or rel.suffix==".pyc":
            raise ValueError("FROZEN_MANIFEST_MISMATCH")
        entries[n]=h
    actual={}
    for base,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            p=Path(base)/name
            if p.is_symlink() or not (p.is_dir() or p.is_file()) or "__pycache__" in p.parts:
                raise ValueError("FROZEN_MANIFEST_MISMATCH")
        for name in files:
            p=Path(base)/name; n=p.relative_to(root).as_posix()
            if n=="SHA256SUMS":continue
            content=read_regular(p)
            if entries.get(n)!=hashlib.sha256(content).hexdigest():raise ValueError("FROZEN_MANIFEST_MISMATCH")
            actual[n]=content
    if set(entries)!=set(actual):raise ValueError("FROZEN_MANIFEST_MISMATCH")
    return manifest,actual

def main():
    ap=argparse.ArgumentParser();ap.add_argument("kit",type=Path);ap.add_argument("--pin",required=True)
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--trials",type=int,default=3);ap.add_argument("--scenario")
    a=ap.parse_args()
    # capture content exactly once and execute snapshot, not reopened input files.
    manifest,content=capture(a.kit.absolute(),a.pin)
    out=a.out.absolute()
    if out.is_relative_to(a.kit.absolute()):raise ValueError("output must be outside kit")
    with tempfile.TemporaryDirectory(prefix="sg030-verified-") as td:
        root=Path(td)/"kit";root.mkdir(mode=0o700)
        for n,b in content.items():
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);p.chmod(0o400)
        (root/"SHA256SUMS").write_bytes(manifest);(root/"SHA256SUMS").chmod(0o400)
        for p in root.rglob("*"):
            if p.is_dir():p.chmod(0o500)
        root.chmod(0o500)
        try:
            cmd=[sys.executable,"-I","-B","--check-hash-based-pycs","always",str(root/"run.py"),"--out",str(out),"--trials",str(a.trials)]
            if a.scenario:cmd+=["--scenario",a.scenario]
            proc=subprocess.run(cmd,timeout=300)
            if capture(root,a.pin)!=(manifest,content):raise ValueError("EXECUTION_INTEGRITY_LOST")
            return proc.returncode
        finally:
            root.chmod(0o700)
            for p in root.rglob("*"):
                if p.is_dir():p.chmod(0o700)
                else:p.chmod(0o600)
if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,OSError) as e:raise SystemExit(str(e))
