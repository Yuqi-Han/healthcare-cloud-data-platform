"""Single-host immutable runs with one atomic pointer for all local consumers."""

from pathlib import Path
import json, hashlib, shutil, uuid, tempfile, os
from contextlib import contextmanager
from lake import ROOT

W = ROOT / "work"


def checksum(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def active(w=W):
    key = (w / "CURRENT").read_text().strip()
    if not key.isalnum():
        raise ValueError("Bad snapshot")
    return w / "releases" / key


@contextmanager
def writer(w=W):
    w.mkdir(exist_ok=True, parents=True)
    lock = w / "writer.lock"
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        yield
    finally:
        lock.unlink()


def seal(folder):
    manifest = {
        f.relative_to(folder).as_posix(): checksum(f)
        for f in folder.rglob("*")
        if f.is_file()
    }
    (folder / "inventory.json").write_text(json.dumps(manifest, sort_keys=True))


def verify_run(folder):
    manifest = json.loads((folder / "inventory.json").read_text())
    actual = {
        f.relative_to(folder).as_posix(): checksum(f)
        for f in folder.rglob("*")
        if f.is_file() and f != folder / "inventory.json"
    }
    if manifest != actual:
        raise ValueError("Snapshot changed")


def switch(w, key):
    if not key.isalnum():
        raise ValueError("Invalid version")
    verify_run(w / "releases" / key)
    pending = w / "NEXT"
    pending.write_text(key)
    pending.replace(w / "CURRENT")


def deploy(w, key, site):
    src = w / "releases" / key
    verify_run(src)
    old = w / "before"
    if old.exists():
        raise RuntimeError("Previous export pending review")
    if site.exists():
        site.rename(old)
    try:
        shutil.copytree(src / "docs", site)
        switch(w, key)
    except Exception:
        if site.exists():
            shutil.rmtree(site)
        if old.exists():
            old.rename(site)
        raise
    if old.exists():
        shutil.rmtree(old)


def rebuild():
    from pipeline import render, SITE
    from lake import build
    from assurance import enhance

    with writer():
        key = uuid.uuid4().hex
        folder = W / "releases" / key
        data = build(folder)
        enhance(folder, data)
        render(data, folder / "docs")
        seal(folder)
        deploy(W, key, SITE)
        print("Rebuilt", len(data), "reports", key)


if __name__ == "__main__":
    import sys

    with writer():
        deploy(W, sys.argv[1], ROOT / "docs")
