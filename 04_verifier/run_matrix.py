#!/usr/bin/env python3
"""四态矩阵：逐个 target 跑 verifier.py，原始输出落 evidence/，汇总 mutant_matrix.txt。

用法: python3 04_verifier/run_matrix.py
"""
import json
import os
import subprocess
import time
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
EV = os.path.join(PKG, "evidence")
VERIFIER = os.path.join(HERE, "verifier.py")

TARGETS = [
    ("starter", "02_starter"),
    ("reference", "03_reference/tree"),
    ("alt_1", "variants/alt_1"),
    ("m1_idem_noop", "mutants/m1_idem_noop"),
    ("m2_batch_partial", "mutants/m2_batch_partial"),
    ("m3_rollover_uncapped", "mutants/m3_rollover_uncapped"),
    ("m4_freeze_ignored", "mutants/m4_freeze_ignored"),
    ("m5_summary_period", "mutants/m5_summary_period"),
]

def main():
    os.makedirs(EV, exist_ok=True)
    rows = []
    for name, rel in TARGETS:
        js = "/tmp/mx_%s.json" % name
        if os.path.exists(js):
            os.remove(js)
        p = subprocess.run([sys.executable, VERIFIER, "--target", os.path.join(PKG, rel), "--json", js],
                           capture_output=True, text=True, timeout=600)
        out = p.stdout + p.stderr
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with open(os.path.join(EV, "verify_%s.txt" % name), "w") as f:
            f.write("# date %s\n# target %s\n# exit_code %d\n----\n%s"
                    % (stamp, rel, p.returncode, out))
        data = json.load(open(js)) if os.path.exists(js) else {}
        failed = []
        passed = total = 0
        for g, v in (data.get("groups") or {}).items():
            passed += v["pass"]
            total += v["pass"] + v["fail"]
            failed += [x["check"] for x in v["failed"]]
        rows.append((name, p.returncode, passed, total, failed))
        print("%-22s rc=%d %2d/%2d failed=%s" % (name, p.returncode, passed, total, ",".join(failed) or "-"), flush=True)

    lines = ["pid=19287 四态矩阵（verifier 54 条断言）", "target,exit_code,passed,total,failed_checks"]
    for name, rc, ok, tot, failed in rows:
        lines.append("%s,%d,%d,%d,%s" % (name, rc, ok, tot, ";".join(failed) or "-"))
    with open(os.path.join(EV, "mutant_matrix.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("matrix written:", os.path.join(EV, "mutant_matrix.txt"))

if __name__ == "__main__":
    main()
