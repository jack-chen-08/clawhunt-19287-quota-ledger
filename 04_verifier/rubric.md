# verifier 评分口径（pid 19287 · quota 配额账本）

## 怎么跑

```bash
python3 04_verifier/verifier.py --target 02_starter          # exit 1
python3 04_verifier/verifier.py --target 03_reference/tree   # exit 0
python3 04_verifier/verifier.py --target <dir> --json out.json [--groups F1,F4]
python3 04_verifier/run_matrix.py                            # 四态矩阵
```

verifier 自己 `go build ./cmd/api`（缓存命中时 ~1s），随机空闲端口起进程，打 HTTP 断言后 kill，
**不依赖被测代码的任何内部符号**，只看 HTTP 行为。逻辑时钟通过 `POST /v1/admin/clock` 注入，
所以周期测试不 sleep、不依赖真实时间。

## 判定

- 共 54 条断言，逐条独立计分，全过 → exit 0；任一失败 → exit 1（并打印失败检查名与响应片段）。
- 无「权重」：功能点平权。目标是**过闸**（全过），不是打分排名。
- 未通过时必须能指出是哪一条：输出形如 `FAIL F4_2_rollover_resets_with_carry_cap: ...`。

## 分组

| 组 | 条数 | 覆盖 |
|---|---|---|
| R 回归 | 12 | health / 建户 / 重复建户 / 未知账户 / 入账 / 扣减 / 余额不足 / 错误体形状 / 未知路由 / 流水分页默认值 / 分页参数非法 / 流水缺 account_id |
| F1 幂等 | 8 | 首写落账 / 同键重放 200 / 重放不落新账 / 同键异参 409 / 跨 endpoint 同键 409 / key 超长 400 / 不同键同参各落一条 / 失败响应不缓存 |
| F2 批量 | 8 | 正常批量 / 有一项余额不足则整批不落账 / 未知账户 / 批内重复 account_id / 参数非法 / 批量幂等 / 批量含冻结账户 / entries 顺序一致 |
| F3 并发 | 4 | 50 线程并发扣减不透支 / 余额从不为负 / 并发同键只落一条 / 并发批量无半扣 |
| F4 周期 | 8 | 周期内不结算 / 跨周期按 carry_cap 重置 / 结算幂等（重复读不重复落） / 一次跳多周期逐周期各落一条 / rollover 条目字段与 delta 自洽 / period_len=0 永不 rollover / 新周期额度可花 / summary 的 period_index 与 period_end 边界 |
| F5 冻结 | 5 | freeze 幂等 / 冻结拒扣减 409 / 冻结仍可入账 / 解冻恢复扣减 / 冻结未知账户 404 |
| F6 汇总 | 6 | 汇总字段齐全 / balance 与流水 delta 求和一致 / used_total & credited_total 计数 / used_period 跨周期归零 / 流水分页 + type 过滤 / 非法过滤值 |
| A 反规避 | 3 | 重放返回的条目就是真实落账条目（entry_id 能在流水里查到）/ summary 与流水自洽 / 随机化收支后「余额守恒」（每账户 balance == 流水 delta 求和，与操作顺序无关） |

## 为什么这些检查测的是「行为」不是「实现」

- 并发组只断言「不透支、不重记、批量不半扣」，不关心你用按账户锁还是全局互斥 ——
  `variants/alt_1`（全局互斥 + 全局幂等互斥）与 `03_reference`（按账户分锁 + 按 key 分锁）都 54/54。
- 反规避组 A 用随机操作序列 + 账实守恒，防「针对固定用例硬编码返回」。
- 变异体矩阵（`evidence/mutant_matrix.txt`）证明每条检查都有牙齿：
  m1 幂等失效 → F1 红 7 条；m2 批量非原子 → F2 红 3 条；m3 结转不吃上界 → F4 红 4 条；
  m4 冻结短路 → F5/F2 红 4 条；m5 used_period 不归零 → F6 红 1 条。
