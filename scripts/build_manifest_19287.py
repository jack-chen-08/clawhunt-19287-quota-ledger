#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_manifest_19287.py — 生成 pid 19287 的 evidence/manifest.json（schema 1.0）。

用法：python3 scripts/build_manifest_19287.py            # 在包根跑，写 evidence/manifest.json
      python3 scripts/build_manifest_19287.py --root .   # 显式指定包根
只读文件、只写 evidence/manifest.json。files 段不含 manifest.json 自身与
evidence/SHA256SUMS.txt（后者在 manifest 之后生成，否则递归）。
"""
import hashlib
import json
import os
import sys

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build"}
EXCLUDE = {"evidence/manifest.json", "evidence/SHA256SUMS.txt"}


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def files_section(root):
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel in EXCLUDE:
                continue
            out.append({"path": rel, "sha256": sha256_of(full)})
    return sorted(out, key=lambda e: e["path"])


def criteria():
    M = "evidence/mutant_matrix.txt"
    VR = "evidence/verify_reference.txt"
    VS = "evidence/verify_starter.txt"
    return [
        {"id": "C01",
         "requirement": "一、回归：既有接口（开账户/入账/扣减/账本分页）行为不被改动（R-01..R-12 全绿）",
         "check": "python3 04_verifier/verifier.py --target 03_reference/tree（R 组 12 条）",
         "status": "PASS",
         "observed_result": "R 组 12 条全过；reference 总 54/54，exit 0；starter R 组 12/12 也过（回归面不依赖缺陷位）",
         "evidence": [{"path": VR, "locator": "line 12 (R pass=12 fail= 0)"},
                      {"path": VS, "locator": "R 组节"}]},
        {"id": "C02",
         "requirement": "二、扣减幂等：同 key 回放同回执不二次扣；同 key 异载荷 409；异 key 不拦；并发同 key 单写",
         "check": "04_verifier/verifier.py F1 组 8 条 + F3_3",
         "status": "PASS",
         "observed_result": "reference 与 alt_1 均 54/54；m1_idem_noop 红 F1_2 F1_3 F1_4 F1_5 F1_7 F2_6 F3_3（47/54）；starter 红 F1 5 条",
         "evidence": [{"path": M, "locator": "line 6 (m1_idem_noop)"},
                      {"path": VR, "locator": "line 6 (F1 pass= 8 fail= 0)"},
                      {"path": "evidence/verify_m1_idem_noop.txt", "locator": "F1 节 + 末行 TOTAL 47/54"}]},
        {"id": "C03",
         "requirement": "三、批量扣减原子：全成或全败、余额不足/未知账户/重复账户 4xx、回执有序、幂等",
         "check": "04_verifier/verifier.py F2 组 8 条",
         "status": "PASS",
         "observed_result": "reference F2 8/8；m2_batch_partial 红 F2_2 F2_3 F2_7（51/54）；starter F2 0/8",
         "evidence": [{"path": M, "locator": "line 7 (m2_batch_partial)"},
                      {"path": VR, "locator": "line 7 (F2 pass= 8 fail= 0)"},
                      {"path": "evidence/verify_m2_batch_partial.txt", "locator": "末行 TOTAL 51/54"}]},
        {"id": "C04",
         "requirement": "四、并发防透支：多线程同 key 只写一笔；跨账户并发扣减不超支（余额不为负）",
         "check": "04_verifier/verifier.py F3 组 4 条（50 线程同 key、多账户并发批）",
         "status": "PASS",
         "observed_result": "reference F3 4/4；starter 红 F3_3/F3_4；m1 同时红 F3_3",
         "evidence": [{"path": VR, "locator": "line 8 (F3 pass= 4 fail= 0)"},
                      {"path": "evidence/verify_starter.txt", "locator": "F3 节"}]},
        {"id": "C05",
         "requirement": "五、周期结转：到期按 carry_cap 上界结转、重复结转幂等、跨多周期跳跃、新额度可花",
         "check": "04_verifier/verifier.py F4 组 8 条（逻辑时钟注入 POST /v1/admin/clock）",
         "status": "PASS",
         "observed_result": "reference F4 8/8；m3_rollover_uncapped 红 F4_2 F4_4 F4_5 F4_7 + F6_5（49/54）；starter F4 2/8",
         "evidence": [{"path": M, "locator": "line 8 (m3_rollover_uncapped)"},
                      {"path": VR, "locator": "line 9 (F4 pass= 8 fail= 0)"},
                      {"path": "evidence/verify_m3_rollover_uncapped.txt", "locator": "末行 TOTAL 49/54"}]},
        {"id": "C06",
         "requirement": "六、账户冻结：冻结后拒扣减、仍可入账（credit）、解冻后恢复扣减；冻结账户批量扣 4xx",
         "check": "04_verifier/verifier.py F5 组 5 条",
         "status": "PASS",
         "observed_result": "reference F5 5/5；m4_freeze_ignored 红 F5_2 F5_3 F5_4 + F2_7（50/54）",
         "evidence": [{"path": M, "locator": "line 9 (m4_freeze_ignored)"},
                      {"path": VR, "locator": "line 10 (F5 pass= 5 fail= 0)"},
                      {"path": "evidence/verify_m4_freeze_ignored.txt", "locator": "末行 TOTAL 50/54"}]},
        {"id": "C07",
         "requirement": "七、汇总与账本对账：summary 字段齐、balance 与账本一致、计数器正确、used 跨周期归零、账本过滤分页",
         "check": "04_verifier/verifier.py F6 组 6 条",
         "status": "PASS",
         "observed_result": "reference F6 6/6；m5_summary_period 红 F6_4（53/54）",
         "evidence": [{"path": M, "locator": "line 10 (m5_summary_period)"},
                      {"path": VR, "locator": "line 11 (F6 pass= 6 fail= 0)"},
                      {"path": "evidence/verify_m5_summary_period.txt", "locator": "末行 TOTAL 53/54"}]},
        {"id": "C08",
         "requirement": "八、反规避（A 组）：断言不靠单一实现；参考解与另一套等价实现（全局互斥版 alt_1）同分；starter 不送分",
         "check": "04_verifier/run_matrix.py 八目标矩阵（同一支 verifier 跑全部目标）",
         "status": "PASS",
         "observed_result": "starter 24/54、reference 54/54、alt_1 54/54、m1 47、m2 51、m3 49、m4 50、m5 53；alt_1 与 reference 断言级一致",
         "evidence": [{"path": M, "locator": "lines 3-10（八目标全表）"},
                      {"path": "evidence/verify_alt_1.txt", "locator": "末行 TOTAL 54/54"},
                      {"path": "evidence/local_env.txt", "locator": "lines 1-6（环境与命令）"}]},
    ]


def main():
    argv = sys.argv[1:]
    root = os.getcwd()
    if "--root" in argv:
        root = os.path.abspath(argv[argv.index("--root") + 1])
    manifest = {
        "schema_version": "1.0",
        "project": "19287 · 配额账本服务 quota —— Go 微服务功能开发题（困难，四态包）",
        "scope_reviewed": {"by": "梁文倩（no1）", "at": "2026-12-29",
                           "report": "evidence/review_scope_20261229.md"},
        "rights_privacy_reviewed": {"by": "梁文倩（no1）", "at": "2026-12-29",
                                    "report": "evidence/review_rights_20261229.md"},
        "files": files_section(root),
        "criteria": criteria(),
    }
    out = os.path.join(root, "evidence/manifest.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("wrote %s files=%d criteria=%d" % (out, len(manifest["files"]), len(manifest["criteria"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
