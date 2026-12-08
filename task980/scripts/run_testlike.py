#!/usr/bin/env python3
"""Minimal runner for the subset of nihtest .test syntax used by libzip
open_*.test files: program / file / arguments / return / stdout / stderr
with inline-data blocks. Runs our compiled tryopen against the fixed lib."""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = "/srv/fb2/mei8085/0980-libzip-1-51c59888"
TRYOPEN = os.path.join(ROOT, "task980/prog/tryopen")
DATA_DIRS = [
    os.path.join(ROOT, "regress/data"),
    os.path.join(ROOT, "task980/fixtures"),
    os.path.join(ROOT, "task980/fixtures/manyfiles"),
    os.path.join(ROOT, "build/regress"),
    os.path.join(ROOT, "build"),
    os.path.join(ROOT, "regress"),
    ROOT,
]


def find_data(datafile):
    for d in DATA_DIRS:
        p = os.path.join(d, datafile)
        if os.path.exists(p):
            return p
    return None


def parse_test(path):
    lines = open(path, "r", encoding="utf-8").read().splitlines()
    cfg = {"files": {}, "args": [], "rc": 0, "stdout": "", "stderr": ""}
    i = 0
    block = None
    buf = []
    while i < len(lines):
        ln = lines[i]
        if block is not None:
            if ln == "end-of-inline-data":
                cfg[block] = "\n".join(buf) + "\n"
                block = None
                buf = []
            else:
                buf.append(ln)
            i += 1
            continue
        if ln.startswith("program "):
            cfg["program"] = ln[len("program "):].strip()
        elif ln.startswith("file "):
            parts = ln.split()
            cfg["files"][parts[1]] = parts[2]
        elif ln.startswith("arguments "):
            cfg["args"] = shlex.split(ln[len("arguments "):])
        elif ln.startswith("return "):
            cfg["rc"] = int(ln.split()[1])
        elif ln in ("stdout", "stderr"):
            block = ln
        i += 1
    return cfg


def run_one(test_path, run_root):
    name = os.path.basename(test_path)
    cfg = parse_test(test_path)
    rundir = os.path.join(run_root, name.replace(".test", ""))
    os.makedirs(rundir, exist_ok=True)
    missing = []
    for argname, datafile in cfg["files"].items():
        src = find_data(datafile)
        dst = os.path.join(rundir, argname)
        if os.path.lexists(dst):
            os.remove(dst)
        if src is None:
            missing.append(datafile)
            # Create an empty placeholder (e.g. nihtest '{}' empty file).
            open(dst, "wb").close()
        else:
            shutil.copy2(src, dst)
    if missing:
        print(f"=== {name}: SKIP (missing fixtures: {sorted(set(missing))})")
        return None
    proc = subprocess.run([TRYOPEN] + cfg["args"], cwd=rundir,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ok = (proc.returncode == cfg["rc"] and proc.stdout == cfg["stdout"]
          and proc.stderr == cfg["stderr"])
    print(f"=== {name}: {'PASS' if ok else 'FAIL'} (rc got {proc.returncode}, want {cfg['rc']})")
    if not ok:
        if proc.stdout != cfg["stdout"]:
            print("--- stdout diff (want | got) ---")
            import difflib
            for line in difflib.unified_diff(cfg["stdout"].splitlines(),
                                             proc.stdout.splitlines(),
                                             "want", "got", lineterm=""):
                print(line)
        if proc.stderr != cfg["stderr"]:
            print("--- stderr diff ---")
            import difflib
            for line in difflib.unified_diff(cfg["stderr"].splitlines(),
                                             proc.stderr.splitlines(),
                                             "want", "got", lineterm=""):
                print(line)
    return ok


def main():
    tests = sys.argv[1:] or [
        os.path.join(ROOT, "regress/open_incons_overlap.test"),
        os.path.join(ROOT, "regress/open_incons_span.test"),
        os.path.join(ROOT, "regress/open_incons.test"),
    ]
    run_root = os.path.join(ROOT, "task980/run")
    os.makedirs(run_root, exist_ok=True)
    results = [run_one(t, run_root) for t in tests]
    passed = sum(1 for r in results if r is True)
    failed = sum(1 for r in results if r is False)
    skipped = sum(1 for r in results if r is None)
    print(f"\n{passed} passed, {failed} failed, {skipped} skipped of {len(results)} test files")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
