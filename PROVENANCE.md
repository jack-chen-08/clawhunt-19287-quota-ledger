# PROVENANCE · 来源、许可与边界（pid 19287 · 配额账本服务 quota）

## 来源

- 题库定位：ClawHunt 平台 pid 19287「B5 功能开发·Go 微服务·困难」——多租户配额账本子系统。
- 场景与代码：**全为本次自写**。配额账本（周期发放 / 幂等扣减 / 原子批量 / 并发防透支 /
  结转上界 / 冻结校验 / 汇总对账）是通用后端功能面，本包按公开常识重写，未复制任何第三方代码或题库内容。
- 依赖：Go 1.22 标准库（实测工具链 go1.26.8），`go.mod` 只有 `module clawhunt.local/quota` 与 `go 1.22`，
  **零 require**；verifier 只用 python3 标准库（subprocess、urllib.request、threading、json）。
- 数据：**无静态数据文件**。账户 id（`f1-acct`、`acct-a`、`c-0001` 等）、流水、周期与逻辑时钟
  全部由 verifier 运行期请求合成，**无生产数据、无真实客户、无个人信息、无凭证**。

## 生成链（谁从谁派生）

| 产物 | 来源 | 派生方式 |
| --- | --- | --- |
| `02_starter/` | 手写（2026-12-28 首轮） | 5 处缺陷位为空实现：`f_idem.go` / `f_batch.go` / `f_rollover.go` / `f_freeze.go` / `f_summary.go`，`f_lock.go` 为空锁 |
| `03_reference/tree/` | 手写补全（2026-12-28 首轮） | 在 starter 同一 layout 上补全 5 处缺陷位（按账户分锁 + 按 key 分锁），`cmd/api` 与 HTTP 契约不变 |
| `variants/alt_1/` | 参考解改锁策略 | 换成全局互斥口径（同一行为、不同并发实现），用于证明断言只看 HTTP 行为 |
| `mutants/m1..m5/` | 参考解 | 各换回**一处** starter 缺陷（m1 幂等、m2 批量原子、m3 结转上界、m4 冻结扣减、m5 周期汇总） |
| `04_verifier/verifier.py` | 独立编写（不看参考解内部符号） | 只 `go build` + 打 HTTP 断言，逻辑时钟走 `POST /v1/admin/clock`，周期测试不 sleep |
| `evidence/verify_*.txt` | `04_verifier/run_matrix.py` 实跑 | 每文件头三行 `# date` / `# target` / `# exit_code`，正文为断言原始读数 |
| `evidence/mutant_matrix.txt` | `run_matrix.py` 汇格汇总 | 行=断言、列=八目标、格=pass/fail |

**不可手改**：`evidence/verify_*.txt`、`evidence/mutant_matrix.txt`、`evidence/SHA256SUMS.txt`、
`source-manifest.json` 一律由脚本生成；改了源文件必须重跑 `run_matrix.py` 再重生清单。

## 许可

- 代码、断言、判据、变体与文档：MIT（全文见 `05_license/LICENSE`），权利授权声明见包根 `RIGHTS.md`。
- 授权明确覆盖 AI 模型训练与评测，允许改写、加工与再分发；二次分发保留 `LICENSE`、`RIGHTS.md` 与本文件。
- 不含授权的内容：无（无第三方组件、无商业字体/图库、无客户素材）。

## 边界（已知限制）

- 不联网、不调外部服务；verifier 只连本机 `127.0.0.1` 随机空闲端口。
- 存储是进程内结构体（`store.go`），不落盘、不持久化；重启即清空。
- 并发断言是行为级（定次幂等 + 并发不透支 + 计数一致），不做 Go `-race` 检测。
- 无鉴权/多实例/分布式锁；时间由逻辑时钟注入，不测真实周期流逝。
- Dockerfile 仅做静态校对（本机 docker 无 socket 权限，未实跑 `docker build`）。
- 出处与时间：2026-12-28 首轮构建，2026-12-29 收口（改名 evidence/、补四件与清单），
  本机 WSL · go1.26.8 · python3 实跑，读数见 `evidence/`。
