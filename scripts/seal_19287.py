#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""seal_19287.py — 生成 source-manifest.json（逐文件 SHA256 台账，供 verify_sources.py 自校）。

用法：python3 scripts/seal_19287.py [--root .]
排除：source-manifest.json 自身、evidence/SHA256SUMS.txt（后者在 source-manifest 之后生成）。
"""
import hashlib
import json
import os
import sys

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build"}
EXCLUDE = {"source-manifest.json", "evidence/SHA256SUMS.txt"}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    argv = sys.argv[1:]
    root = os.getcwd()
    if "--root" in argv:
        root = os.path.abspath(argv[argv.index("--root") + 1])
    files = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            if f.endswith(".pyc"):
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel in EXCLUDE:
                continue
            files[rel] = sha(full)
    man = {"builder": "no1 (ClawHunt) · 2026-12-29", "file_count": len(files), "files": files}
    out = os.path.join(root, "source-manifest.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote %s files=%d" % (out, len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
