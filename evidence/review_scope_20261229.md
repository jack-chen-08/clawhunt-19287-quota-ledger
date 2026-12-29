# 范围与交付物复核（review_scope_20261229.md · pid 19287）

复核口径：把平台 `acceptance_criteria` 五条、题面 §4「六组语义」、§5 逐条对照表，
与本包实际盘上文件逐项对拍（只读，不改包）。复核人：梁文倩（no1），2026-12-29。

## 一、验收标准五条 → 交付物 → 证据位

| AC | 要求 | 本包交付物 | 证据（文件 · 定位） | 判定 |
| --- | --- | --- | --- | --- |
| 1 | 完整的 Go 微服务功能开发题（说明 / 初始 workspace / 参考解 / verifier 齐全） | `01_requirement/需求说明.md`、`02_starter/`、`03_reference/tree/`、`04_verifier/verifier.py` | `README.md`「包内布局」节；`evidence/local_env.txt` 1–6 行 | 满足 |
| 2 | 环境独立启动、稳定复现 | `02_starter/go.mod`（Go 1.22 零依赖）、`PORT` 与逻辑时钟可注入 | `evidence/local_env.txt`（go1.26.8 / Python 3.13.18）；`evidence/verify_reference.txt` 头 3 行 date/target/exit_code；`RUN_LOG.md`「复跑命令」节 | 满足 |
| 3 | verifier 独立设计、覆盖功能与回归 | `04_verifier/verifier.py` 54 条断言 8 组：R 12 / F1 8 / F2 8 / F3 4 / F4 8 / F5 5 / F6 6 / A 3 | `04_verifier/rubric.md` 分组表；`evidence/mutant_matrix.txt` 首行 `54 条断言` | 满足 |
| 4 | 不完整实现不通过、正确实现均通过 | `02_starter` 24/54；`mutants/m1..m5` 各红对应组；`03_reference/tree` 与 `variants/alt_1` 均 54/54 | `evidence/mutant_matrix.txt` 4–12 行；`evidence/verify_*.txt` 末行 `TOTAL n/54` | 满足 |
| 5 | 来源与授权说明 | `05_license/LICENSE`（MIT）＋`05_license/来源说明.md`；包根 `RIGHTS.md`（勾 B 原创合成）、`SOURCES.md`、`PROVENANCE.md` | `RIGHTS.md` 勾选块第 1 行；`SOURCES.md` 位置映射表 | 满足 |

## 二、题面 §4 六组语义 → 断言组 → 变异体

| 语义组 | 断言组 | 变异体 | 变异体读数 |
| --- | --- | --- | --- |
| ① 扣减幂等（同 key 回放 / 冲突 / 异 key 不拦） | F1 8 条 + F3_3 | `m1_idem_noop` | 47/54，红 F1_2 F1_3 F1_4 F1_5 F1_7 F2_6 F3_3 |
| ② 批量扣减原子（全成或全败、行后余额、回执有序） | F2 8 条 | `m2_batch_partial` | 51/54，红 F2_2 F2_3 F2_7 |
| ③ 并发防透支（同 key 并发单写、跨账户并发一致） | F3 4 条 | 无独立变异体（由 m1 覆盖 F3_3；并发不透支由 R/F3 组合断言） | — |
| ④ 周期结转吃 carry_cap、幂等、多周期跳跃 | F4 8 条 | `m3_rollover_uncapped` | 49/54，红 F4_2 F4_4 F4_5 F4_7 F6_5 |
| ⑤ 冻结（冻结拒扣、允许入账、解冻恢复） | F5 5 条 | `m4_freeze_ignored` | 50/54，红 F2_7 F5_2 F5_3 F5_4 |
| ⑥ 周期汇总与账本对账（含 used 跨周期归零、分页过滤） | F6 6 条 + A2 | `m5_summary_period` | 53/54，红 F6_4 |

## 三、结构与命名复核（本轮收口项）

- 包根四件：`RIGHTS.md` / `SOURCES.md` / `Dockerfile` / `.dockerignore` 齐；`RIGHTS.md` 勾选块恰好 1 项（B）。
- 母版三件名：`README.md` / `RUN_LOG.md` / `01_requirement/需求说明.md` 均为规定名，无别名副本。
- 证据目录只留 `evidence/`（旧 `05-evidence/` 已改名，包内 0 处残留引用）。
- `evidence/manifest.json`：8 条 criteria（C01–C08）与 8 组断言一一对应；`scope_reviewed` / `rights_privacy_reviewed` 均为 `{by,at,report}` 对象，report 指向本目录两份复核件。
- 自查结论：**范围无缺口、无越界**（不含 19284 的任何内容；包内无第三方素材、无凭据、无真实数据）。

## 四、发现的边界（已写入 PROVENANCE「边界」节）

1. 无 `-race` 并发检测；并发断言是行为级。
2. 存储为进程内结构体，不持久化。
3. Dockerfile 未实跑（本机 docker 无 socket 权限），只做静态校对。
