#!/usr/bin/env python3
"""19287 verifier —— 配额账本服务（Go 微服务）功能验收器。

用法:
    python3 verifier.py --target 02_starter         # 期望失败 (exit 1)
    python3 verifier.py --target 03_reference/tree  # 期望通过 (exit 0)
    python3 verifier.py --target <dir> --json out.json

做法: 在 target 目录 go build ./cmd/api → 起进程（随机空闲端口）→ 打 HTTP 断言 → 关进程。
分组: R 回归(既有能力) / F1 幂等 / F2 原子批量 / F3 并发 / F4 周期重置 /
      F5 冻结语义 / F6 汇总与分页 / A 反规避。
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = ""
T0 = 1700000000

RESULTS = []  # (group, name, ok, detail)


def call(method, path, body=None, headers=None, timeout=20):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            ctype = r.headers.get("Content-Type", "")
            try:
                parsed = json.loads(raw) if raw else None
            except Exception:
                parsed = None
            return r.status, parsed, raw, ctype
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        ctype = e.headers.get("Content-Type", "")
        try:
            parsed = json.loads(raw) if raw else None
        except Exception:
            parsed = None
        return e.code, parsed, raw, ctype


def post(path, body=None, headers=None):
    return call("POST", path, body, headers)


def get(path, headers=None):
    return call("GET", path, None, headers)


def clock(now):
    st, _, _, _ = post("/v1/admin/clock", {"now": now})
    assert st == 200, "set clock failed: %s" % st


def new_acct(aid, quota=100, period_len=0, carry_cap=0, plan="pro"):
    st, body, raw, _ = post("/v1/accounts", {
        "account_id": aid, "plan": plan, "quota_limit": quota,
        "period_len": period_len, "carry_cap": carry_cap,
    })
    assert st == 201, "create account %s -> %s %s" % (aid, st, raw[:120])
    return body


def bal(aid):
    st, body, raw, _ = get("/v1/accounts/" + aid)
    assert st == 200, "get account %s -> %s" % (aid, st)
    return body["balance"]


def ledger_total(aid, typ=""):
    q = "/v1/ledger?account_id=%s&page=1&page_size=50" % aid
    if typ:
        q += "&type=" + typ
    st, body, raw, _ = get(q)
    assert st == 200, "ledger %s -> %s %s" % (aid, st, raw[:120])
    return body["total"]


def all_entries(aid):
    out, page = [], 1
    while True:
        st, body, raw, _ = get("/v1/ledger?account_id=%s&page=%d&page_size=50" % (aid, page))
        assert st == 200, "ledger %s -> %s" % (aid, st)
        out.extend(body["items"])
        if page >= body["pages"] or not body["items"]:
            break
        page += 1
    return out


CHECKS = []


def check(group, name):
    def deco(fn):
        CHECKS.append((group, name, fn))
        return fn
    return deco


# ---------------------------------------------------------------- R 回归
@check("R", "R1_health")
def _():
    st, body, _, _ = get("/health")
    assert st == 200 and body.get("status") == "ok", (st, body)


@check("R", "R2_create_account")
def _():
    clock(T0)
    a = new_acct("r-acct-1", quota=100)
    assert a["balance"] == 100 and a["state"] == "active" and a["period_index"] == 0, a
    assert a["quota_limit"] == 100 and a["period_start"] == T0, a


@check("R", "R3_duplicate_account")
def _():
    st, body, _, _ = post("/v1/accounts", {"account_id": "r-acct-1", "quota_limit": 5})
    assert st == 409 and body["code"] == "ACCOUNT_EXISTS", (st, body)


@check("R", "R4_get_unknown_account")
def _():
    st, body, _, _ = get("/v1/accounts/no-such-acct")
    assert st == 404 and body["code"] == "ACCOUNT_NOT_FOUND", (st, body)


@check("R", "R5_credit")
def _():
    st, body, _, _ = post("/v1/credit", {"account_id": "r-acct-1", "units": 30, "ref": "topup"})
    assert st == 201, (st, body)
    assert body["type"] == "credit" and body["units"] == 30 and body["delta"] == 30, body
    assert body["balance_after"] == 130, body


@check("R", "R6_charge")
def _():
    st, body, _, _ = post("/v1/charge", {"account_id": "r-acct-1", "units": 20, "ref": "use"})
    assert st == 201 and body["delta"] == -20 and body["balance_after"] == 110, (st, body)


@check("R", "R7_insufficient")
def _():
    before = ledger_total("r-acct-1")
    st, body, _, _ = post("/v1/charge", {"account_id": "r-acct-1", "units": 999, "ref": "big"})
    assert st == 409 and body["code"] == "INSUFFICIENT_FUNDS", (st, body)
    assert ledger_total("r-acct-1") == before, "failed charge must not write"
    assert bal("r-acct-1") == 110


@check("R", "R8_error_body_shape")
def _():
    st, body, raw, ctype = post("/v1/charge", {"account_id": "r-acct-1", "units": 0, "ref": "z"})
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)
    assert isinstance(body.get("reason"), str) and body["reason"], body
    assert "application/json" in ctype, ctype


@check("R", "R9_unknown_route")
def _():
    st, body, _, _ = get("/v1/definitely-not-here")
    assert st == 404 and body["code"] == "NOT_FOUND", (st, body)


@check("R", "R10_ledger_default_paging")
def _():
    st, body, _, _ = get("/v1/ledger?account_id=r-acct-1")
    assert st == 200, (st, body)
    assert body["page"] == 1 and body["page_size"] == 10, body
    assert body["total"] == 3 and body["pages"] == 1, body
    seqs = [e["seq"] for e in body["items"]]
    assert seqs == sorted(seqs), seqs


@check("R", "R11_bad_pagination")
def _():
    st, body, _, _ = get("/v1/ledger?account_id=r-acct-1&page=1&page_size=0")
    assert st == 400 and body["code"] == "INVALID_PAGINATION", (st, body)


@check("R", "R12_ledger_requires_account")
def _():
    st, body, _, _ = get("/v1/ledger?page=1&page_size=5")
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)


# ---------------------------------------------------------------- F1 幂等
@check("F1", "F1_1_first_key_writes")
def _():
    clock(T0)
    new_acct("f1-acct", quota=100)
    st, body, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 10, "ref": "top"},
                          {"Idempotency-Key": "f1-k1"})
    assert st == 201, (st, body)
    globals()["F1_FIRST"] = body


@check("F1", "F1_2_replay_same_key")
def _():
    first = globals()["F1_FIRST"]
    st, body, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 10, "ref": "top"},
                          {"Idempotency-Key": "f1-k1"})
    assert st == 200, (st, body)
    assert body["entry_id"] == first["entry_id"], (body, first)
    assert body == first, (body, first)


@check("F1", "F1_3_replay_no_double_write")
def _():
    assert bal("f1-acct") == 110, bal("f1-acct")
    assert ledger_total("f1-acct") == 2, ledger_total("f1-acct")


@check("F1", "F1_4_conflict_same_key_diff_payload")
def _():
    st, body, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 11, "ref": "top"},
                          {"Idempotency-Key": "f1-k1"})
    assert st == 409 and body["code"] == "IDEM_CONFLICT", (st, body)


@check("F1", "F1_5_conflict_same_key_other_endpoint")
def _():
    st, body, _, _ = post("/v1/charge", {"account_id": "f1-acct", "units": 10, "ref": "top"},
                          {"Idempotency-Key": "f1-k1"})
    assert st == 409 and body["code"] == "IDEM_CONFLICT", (st, body)
    assert ledger_total("f1-acct") == 2


@check("F1", "F1_6_key_too_long")
def _():
    before = ledger_total("f1-acct")
    st, body, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 1, "ref": "x"},
                          {"Idempotency-Key": "k" * 65})
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)
    assert ledger_total("f1-acct") == before


@check("F1", "F1_7_different_key_same_payload")
def _():
    st1, b1, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 10, "ref": "top"},
                         {"Idempotency-Key": "f1-k7a"})
    st2, b2, _, _ = post("/v1/credit", {"account_id": "f1-acct", "units": 10, "ref": "top"},
                         {"Idempotency-Key": "f1-k7b"})
    assert st1 == 201 and st2 == 201, (st1, st2)
    assert b1["entry_id"] != b2["entry_id"], (b1, b2)
    assert bal("f1-acct") == 130, bal("f1-acct")


@check("F1", "F1_8_failed_response_not_cached")
def _():
    new_acct("f1-acct2", quota=100)
    st1, b1, _, _ = post("/v1/charge", {"account_id": "f1-acct2", "units": 200, "ref": "r"},
                         {"Idempotency-Key": "f1-k8"})
    assert st1 == 409 and b1["code"] == "INSUFFICIENT_FUNDS", (st1, b1)
    post("/v1/credit", {"account_id": "f1-acct2", "units": 200, "ref": "top"})
    st2, b2, _, _ = post("/v1/charge", {"account_id": "f1-acct2", "units": 200, "ref": "r"},
                         {"Idempotency-Key": "f1-k8"})
    assert st2 == 201, "error response must not be cached: %s %s" % (st2, b2)
    assert bal("f1-acct2") == 100, bal("f1-acct2")


# ---------------------------------------------------------------- F2 原子批量
@check("F2", "F2_1_batch_ok")
def _():
    clock(T0)
    for a in ("f2-a", "f2-b", "f2-c"):
        new_acct(a, quota=100)
    st, body, _, _ = post("/v1/charge:batch", {
        "items": [{"account_id": "f2-a", "units": 10},
                  {"account_id": "f2-b", "units": 20},
                  {"account_id": "f2-c", "units": 30}],
        "ref": "batch-1"})
    assert st == 201, (st, body)
    assert isinstance(body.get("batch_id"), str) and body["batch_id"], body
    assert len(body["entries"]) == 3, body
    assert body["balances"] == {"f2-a": 90, "f2-b": 80, "f2-c": 70}, body["balances"]
    assert bal("f2-a") == 90 and bal("f2-b") == 80 and bal("f2-c") == 70


@check("F2", "F2_2_batch_all_or_nothing_insufficient")
def _():
    totals = {a: ledger_total(a) for a in ("f2-a", "f2-b", "f2-c")}
    st, body, _, _ = post("/v1/charge:batch", {
        "items": [{"account_id": "f2-a", "units": 5},
                  {"account_id": "f2-b", "units": 999},
                  {"account_id": "f2-c", "units": 5}],
        "ref": "batch-2"})
    assert st == 409 and body["code"] == "INSUFFICIENT_FUNDS", (st, body)
    assert body.get("account_id") == "f2-b", body
    for a in ("f2-a", "f2-b", "f2-c"):
        assert ledger_total(a) == totals[a], "batch failure leaked writes on " + a
    assert bal("f2-a") == 90 and bal("f2-c") == 70


@check("F2", "F2_3_batch_unknown_account")
def _():
    totals = {a: ledger_total(a) for a in ("f2-a", "f2-b")}
    st, body, _, _ = post("/v1/charge:batch", {
        "items": [{"account_id": "f2-a", "units": 5},
                  {"account_id": "f2-ghost", "units": 5}],
        "ref": "batch-3"})
    assert st == 404 and body["code"] == "ACCOUNT_NOT_FOUND", (st, body)
    for a in ("f2-a", "f2-b"):
        assert ledger_total(a) == totals[a], "batch failure leaked writes on " + a


@check("F2", "F2_4_batch_duplicate_account")
def _():
    st, body, _, _ = post("/v1/charge:batch", {
        "items": [{"account_id": "f2-a", "units": 1}, {"account_id": "f2-a", "units": 1}],
        "ref": "batch-4"})
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)


@check("F2", "F2_5_batch_bad_args")
def _():
    st, body, _, _ = post("/v1/charge:batch", {"items": [], "ref": "x"})
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)
    st, body, _, _ = post("/v1/charge:batch", {"items": [{"account_id": "f2-a", "units": 0}], "ref": "x"})
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)


@check("F2", "F2_6_batch_idempotent")
def _():
    payload = {"items": [{"account_id": "f2-a", "units": 3}, {"account_id": "f2-b", "units": 4}], "ref": "batch-6"}
    st1, b1, _, _ = post("/v1/charge:batch", payload, {"Idempotency-Key": "f2-k6"})
    assert st1 == 201, (st1, b1)
    after_first = (bal("f2-a"), bal("f2-b"))
    st2, b2, _, _ = post("/v1/charge:batch", payload, {"Idempotency-Key": "f2-k6"})
    assert st2 == 200, (st2, b2)
    assert b2["batch_id"] == b1["batch_id"], (b1, b2)
    assert (bal("f2-a"), bal("f2-b")) == after_first, "batch replay must not charge twice"


@check("F2", "F2_7_batch_frozen_account")
def _():
    post("/v1/accounts/f2-c/freeze")
    totals = {a: ledger_total(a) for a in ("f2-a", "f2-c")}
    st, body, _, _ = post("/v1/charge:batch", {
        "items": [{"account_id": "f2-a", "units": 1}, {"account_id": "f2-c", "units": 1}],
        "ref": "batch-7"})
    assert st == 409 and body["code"] == "ACCOUNT_FROZEN", (st, body)
    for a in ("f2-a", "f2-c"):
        assert ledger_total(a) == totals[a], "frozen batch leaked writes on " + a
    post("/v1/accounts/f2-c/unfreeze")


@check("F2", "F2_8_batch_entries_ordered")
def _():
    ents = [e for e in all_entries("f2-a") if e["type"] == "charge"]
    seqs = [e["seq"] for e in ents]
    assert seqs == sorted(seqs), seqs
    last = ents[-1]
    assert last["balance_after"] == bal("f2-a"), (last, bal("f2-a"))


# ---------------------------------------------------------------- F3 并发
@check("F3", "F3_1_no_overdraft_under_concurrency")
def _():
    clock(T0)
    new_acct("f3-a", quota=20)
    res = []

    def one(i):
        st, body, _, _ = post("/v1/charge", {"account_id": "f3-a", "units": 1, "ref": "cc"})
        res.append((st, (body or {}).get("code")))

    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(one, range(50)))
    ok = [r for r in res if r[0] == 201]
    bad = [r for r in res if r[0] == 409 and r[1] == "INSUFFICIENT_FUNDS"]
    assert len(ok) == 20, "expected 20 successful charges, got %d (statuses=%s)" % (
        len(ok), sorted(set(r[0] for r in res)))
    assert len(bad) == 30, "expected 30 INSUFFICIENT_FUNDS, got %d" % len(bad)


@check("F3", "F3_2_balance_never_negative")
def _():
    assert bal("f3-a") == 0, bal("f3-a")
    ents = all_entries("f3-a")
    assert sum(e["delta"] for e in ents) == 0, sum(e["delta"] for e in ents)
    neg = [e for e in ents if e["balance_after"] < 0]
    assert not neg, neg


@check("F3", "F3_3_concurrent_same_key_single_write")
def _():
    new_acct("f3-b", quota=100)
    res = []

    def one(i):
        st, body, _, _ = post("/v1/charge", {"account_id": "f3-b", "units": 1, "ref": "same"},
                              {"Idempotency-Key": "f3-k3"})
        res.append((st, (body or {}).get("entry_id")))

    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(one, range(10)))
    assert all(r[0] in (200, 201) for r in res), sorted(set(r[0] for r in res))
    ids = set(r[1] for r in res)
    assert len(ids) == 1, ids
    charges = [e for e in all_entries("f3-b") if e["type"] == "charge"]
    assert len(charges) == 1, "concurrent same-key wrote %d charge entries" % len(charges)
    assert bal("f3-b") == 99, bal("f3-b")


@check("F3", "F3_4_concurrent_batches")
def _():
    new_acct("f3-c", quota=20)
    res = []

    def one(i):
        st, body, _, _ = post("/v1/charge:batch",
                              {"items": [{"account_id": "f3-c", "units": 5}], "ref": "b%d" % i})
        res.append((st, (body or {}).get("code")))

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(one, range(8)))
    ok = [r for r in res if r[0] == 201]
    assert len(ok) == 4, "expected 4 batches to succeed, got %d" % len(ok)
    assert bal("f3-c") == 0, bal("f3-c")


# ---------------------------------------------------------------- F4 周期重置
@check("F4", "F4_1_no_rollover_inside_period")
def _():
    clock(T0)
    new_acct("f4-a", quota=100, period_len=3600, carry_cap=50)
    post("/v1/charge", {"account_id": "f4-a", "units": 30, "ref": "use"})
    assert bal("f4-a") == 70
    clock(T0 + 1800)
    assert ledger_total("f4-a", "rollover") == 0, "rollover inside the same period"
    assert bal("f4-a") == 70


@check("F4", "F4_2_rollover_resets_with_carry_cap")
def _():
    clock(T0 + 3600)
    assert ledger_total("f4-a", "rollover") == 1, ledger_total("f4-a", "rollover")
    assert bal("f4-a") == 150, "expected quota 100 + carry min(70,50)=50 -> 150, got %s" % bal("f4-a")


@check("F4", "F4_3_rollover_is_idempotent")
def _():
    bal("f4-a"); bal("f4-a")
    st, body, _, _ = get("/v1/accounts/f4-a/summary")
    assert st == 200, (st, body)
    assert ledger_total("f4-a", "rollover") == 1, "repeated reads duplicated rollover entries"


@check("F4", "F4_4_multi_period_jump")
def _():
    clock(T0)
    new_acct("f4-b", quota=100, period_len=3600, carry_cap=50)
    clock(T0 + 3 * 3600)
    got = ledger_total("f4-b", "rollover")
    assert got == 3, "3 crossed periods must produce 3 rollover entries, got %d" % got
    assert bal("f4-b") == 150, bal("f4-b")
    # 时钟是全局的：本检查用完归位，避免把 f4-a 一起推到第 3 周期
    clock(T0 + 3600)


@check("F4", "F4_5_rollover_entry_fields")
def _():
    st, body, _, _ = get("/v1/ledger?account_id=f4-a&type=rollover&page=1&page_size=10")
    assert st == 200 and body["total"] == 1, (st, body)
    e = body["items"][0]
    assert e["type"] == "rollover", e
    assert e["period"] == 1, e
    assert e["units"] == 50, "carry should be min(70,50)=50, got %s" % e["units"]
    assert e["balance_after"] == 150, e
    assert e["delta"] == 80, "delta should be 150-70=80, got %s" % e["delta"]


@check("F4", "F4_6_no_period_account_never_rolls")
def _():
    clock(T0)
    new_acct("f4-c", quota=100)
    clock(T0 + 10 * 3600)
    st, body, _, _ = get("/v1/accounts/f4-c")
    assert st == 200 and body["period_index"] == 0 and body["period_end"] == 0, body
    assert ledger_total("f4-c", "rollover") == 0
    assert body["balance"] == 100, body
    clock(T0 + 3600)  # 全局时钟归位，避免影响后续 f4-a 相关检查


@check("F4", "F4_7_new_quota_is_spendable")
def _():
    st, body, _, _ = post("/v1/charge", {"account_id": "f4-a", "units": 150, "ref": "spend-all"})
    assert st == 201 and body["balance_after"] == 0, (st, body)
    st, body, _, _ = post("/v1/charge", {"account_id": "f4-a", "units": 1, "ref": "over"})
    assert st == 409 and body["code"] == "INSUFFICIENT_FUNDS", (st, body)


@check("F4", "F4_8_summary_period_bounds")
def _():
    clock(T0 + 3600)
    st, body, _, _ = get("/v1/accounts/f4-a/summary")
    assert st == 200, (st, body)
    assert body["period_index"] == 1, body
    assert body["period_end"] == T0 + 2 * 3600, body


# ---------------------------------------------------------------- F5 冻结
@check("F5", "F5_1_freeze_idempotent")
def _():
    clock(T0)
    new_acct("f5-a", quota=100)
    st, body, _, _ = post("/v1/accounts/f5-a/freeze")
    assert st == 200 and body["state"] == "frozen", (st, body)
    st, body, _, _ = post("/v1/accounts/f5-a/freeze")
    assert st == 200 and body["state"] == "frozen", (st, body)


@check("F5", "F5_2_frozen_rejects_charge")
def _():
    before = ledger_total("f5-a")
    st, body, _, _ = post("/v1/charge", {"account_id": "f5-a", "units": 1, "ref": "x"})
    assert st == 409 and body["code"] == "ACCOUNT_FROZEN", (st, body)
    assert ledger_total("f5-a") == before and bal("f5-a") == 100


@check("F5", "F5_3_frozen_accepts_credit")
def _():
    st, body, _, _ = post("/v1/credit", {"account_id": "f5-a", "units": 5, "ref": "top"})
    assert st == 201, (st, body)
    assert bal("f5-a") == 105


@check("F5", "F5_4_unfreeze_restores_charge")
def _():
    st, body, _, _ = post("/v1/accounts/f5-a/unfreeze")
    assert st == 200 and body["state"] == "active", (st, body)
    st, body, _, _ = post("/v1/charge", {"account_id": "f5-a", "units": 5, "ref": "ok"})
    assert st == 201 and body["balance_after"] == 100, (st, body)


@check("F5", "F5_5_freeze_unknown_account")
def _():
    st, body, _, _ = post("/v1/accounts/f5-ghost/freeze")
    assert st == 404 and body["code"] == "ACCOUNT_NOT_FOUND", (st, body)


# ---------------------------------------------------------------- F6 汇总/分页
@check("F6", "F6_1_summary_fields")
def _():
    st, body, _, _ = get("/v1/accounts/f5-a/summary")
    assert st == 200, (st, body)
    need = ["account_id", "state", "plan", "quota_limit", "carry_cap", "period_len", "balance",
            "used_period", "used_total", "credited_total", "rollover_entries", "entries_total",
            "period_index", "period_end"]
    missing = [k for k in need if k not in body]
    assert not missing, missing
    assert body["account_id"] == "f5-a" and body["state"] == "active", body


@check("F6", "F6_2_summary_balance_matches_ledger")
def _():
    st, body, _, _ = get("/v1/accounts/f5-a/summary")
    ents = all_entries("f5-a")
    assert body["balance"] == sum(e["delta"] for e in ents), (body["balance"], sum(e["delta"] for e in ents))


@check("F6", "F6_3_summary_counters")
def _():
    st, body, _, _ = get("/v1/accounts/f4-a/summary")
    ents = all_entries("f4-a")
    assert body["entries_total"] == len(ents), (body["entries_total"], len(ents))
    assert body["used_total"] == sum(e["units"] for e in ents if e["type"] == "charge"), body
    assert body["credited_total"] == sum(e["units"] for e in ents if e["type"] == "credit"), body
    assert body["rollover_entries"] == len([e for e in ents if e["type"] == "rollover"]), body


@check("F6", "F6_4_used_period_resets_across_period")
def _():
    st, body, _, _ = get("/v1/accounts/f4-a/summary")
    assert st == 200, (st, body)
    period_charges = [e for e in all_entries("f4-a")
                      if e["type"] == "charge" and e["period"] == body["period_index"]]
    assert body["used_period"] == sum(e["units"] for e in period_charges), (
        body["used_period"], period_charges)
    assert body["used_period"] < body["used_total"], "used_period must reset on rollover"


@check("F6", "F6_5_ledger_filter_and_pages")
def _():
    st, body, _, _ = get("/v1/ledger?account_id=f4-a&type=rollover&page=1&page_size=10")
    assert st == 200, (st, body)
    assert all(e["type"] == "rollover" for e in body["items"]), body["items"]
    assert body["total"] == 1, body

    clock(T0)
    new_acct("f6-12", quota=12)
    for i in range(11):
        st, _, _, _ = post("/v1/charge", {"account_id": "f6-12", "units": 1, "ref": "c%d" % i})
        assert st == 201
    st, body, _, _ = get("/v1/ledger?account_id=f6-12&page=3&page_size=5")
    assert st == 200 and body["total"] == 12 and body["pages"] == 3, body
    assert len(body["items"]) == 2, body


@check("F6", "F6_6_bad_filters")
def _():
    st, body, _, _ = get("/v1/ledger?account_id=f4-a&page=1&page_size=51")
    assert st == 400 and body["code"] == "INVALID_PAGINATION", (st, body)
    st, body, _, _ = get("/v1/ledger?account_id=f4-a&type=bogus")
    assert st == 400 and body["code"] == "BAD_ARG", (st, body)


# ---------------------------------------------------------------- A 反规避
@check("A", "A1_replay_entry_is_real")
def _():
    first = globals()["F1_FIRST"]
    ents = all_entries("f1-acct")
    hits = [e for e in ents if e["entry_id"] == first["entry_id"]]
    assert len(hits) == 1, "replayed entry must exist exactly once in ledger"
    assert hits[0]["units"] == 10 and hits[0]["type"] == "credit", hits[0]


@check("A", "A2_summary_agrees_with_ledger")
def _():
    for a in ("f1-acct", "f2-a", "f3-b", "f4-a"):
        st, body, _, _ = get("/v1/accounts/%s/summary" % a)
        assert st == 200, (a, st)
        assert body["entries_total"] == ledger_total(a), (a, body["entries_total"], ledger_total(a))
        assert body["balance"] == bal(a), (a, body["balance"], bal(a))


@check("A", "A3_conservation_randomized")
def _():
    clock(T0)
    q = 37
    new_acct("a3-acct", quota=q)
    credits, charges = [13, 7, 41], [5, 20, 9, 3]
    for i, u in enumerate(credits):
        st, _, _, _ = post("/v1/credit", {"account_id": "a3-acct", "units": u, "ref": "cr%d" % i})
        assert st == 201
    for i, u in enumerate(charges):
        st, _, _, _ = post("/v1/charge", {"account_id": "a3-acct", "units": u, "ref": "ch%d" % i})
        assert st == 201
    expect = q + sum(credits) - sum(charges)
    assert bal("a3-acct") == expect, (bal("a3-acct"), expect)
    ents = all_entries("a3-acct")
    assert ents[-1]["balance_after"] == expect, ents[-1]
    assert sum(e["delta"] for e in ents) == expect


# ---------------------------------------------------------------- runner
def pick_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def start_service(target, workdir):
    binary = os.path.join(workdir, "svc-under-test")
    env = dict(os.environ)
    env["GOFLAGS"] = env.get("GOFLAGS", "")
    build = subprocess.run(["go", "build", "-o", binary, "./cmd/api"], cwd=target, env=env,
                           capture_output=True, text=True)
    if build.returncode != 0:
        raise RuntimeError("go build failed:\n" + (build.stderr or build.stdout)[-2000:])
    port = pick_port()
    senv = dict(os.environ)
    senv["PORT"] = str(port)
    proc = subprocess.Popen([binary], env=senv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    deadline = time.time() + 20
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read().decode()[-1000:] if proc.stdout else ""
            raise RuntimeError("service exited early: " + out)
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=1) as r:
                if r.status == 200:
                    return proc, port
        except Exception:
            time.sleep(0.15)
    proc.kill()
    raise RuntimeError("service did not become healthy in 20s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--json", default="")
    ap.add_argument("--groups", default="")
    args = ap.parse_args()

    target = os.path.abspath(args.target)
    if not os.path.isdir(target):
        print("target not found: " + target)
        return 2

    global BASE
    workdir = tempfile.mkdtemp(prefix="v19287-")
    proc = None
    try:
        proc, port = start_service(target, workdir)
        BASE = "http://127.0.0.1:%d" % port
        want = set(g for g in args.groups.split(",") if g)
        for group, name, fn in CHECKS:
            if want and group not in want:
                continue
            try:
                fn()
                RESULTS.append((group, name, True, ""))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((group, name, False, "%s: %s" % (type(exc).__name__, exc)))
    except Exception as exc:  # noqa: BLE001
        print("FATAL: %s" % exc)
        return 2
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()

    groups = {}
    for group, name, ok, detail in RESULTS:
        g = groups.setdefault(group, {"pass": 0, "fail": 0, "failed": []})
        if ok:
            g["pass"] += 1
        else:
            g["fail"] += 1
            g["failed"].append({"check": name, "detail": detail[:400]})

    passed = sum(1 for r in RESULTS if r[2])
    failed = len(RESULTS) - passed
    summary = {"target": target, "total": len(RESULTS), "passed": passed, "failed": failed,
               "groups": {k: {"pass": v["pass"], "fail": v["fail"], "failed": v["failed"]}
                          for k, v in groups.items()}}
    for k in sorted(groups):
        v = groups[k]
        print("%-3s pass=%2d fail=%2d" % (k, v["pass"], v["fail"]))
        for f in v["failed"][:4]:
            print("    FAIL %s :: %s" % (f["check"], f["detail"]))
    print("TOTAL %d/%d passed" % (passed, len(RESULTS)))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
