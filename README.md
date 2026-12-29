# 19287 · 配额账本服务 quota —— Go 微服务功能开发题（困难）

多租户 SaaS 的配额子系统：每租户一个进程内账本，额度按周期发放、扣减防透支、
扣减幂等、批量扣减原子、周期边界按结转上界重置、账户可冻结。
starter 只有基础 CRUD（54 条断言过 24 条），**5 处缺陷位**逐一补齐即全绿：
幂等空实现 · 批量非原子 · 结转不吃上界 · 冻结不校验扣减路径 · 汇总/周期边界未实现。

参考解 54/54、等价实现 `variants/alt_1` 54/54、五个变异体各红对应检查、starter 24/54。

## 目录

| 路径 | 内容 |
| --- | --- |
| `01_requirement/需求说明.md` | 题面：背景、初始 workspace、HTTP 契约表、5 处缺陷位、AC 表、验收方式 |
| `02_starter/` | 初始态（24/54）：能 `go build`、基础接口可用，缺陷位是空实现 |
| `03_reference/tree/` | 参考解全量（54/54，按账户分锁 + 按 key 分锁） |
| `variants/alt_1/` | 等价实现（全局互斥口径，54/54）—— 证明不看实现只看行为 |
| `mutants/m1_idem_noop` | 参考解 + 幂等换回空实现 → 红 7 条（F1 5 条 + F2_6 + F3_3）47/54 |
| `mutants/m2_batch_partial` | 参考解 + 批量不原子 → 红 3 条（F2_2/F2_3/F2_7）51/54 |
| `mutants/m3_rollover_uncapped` | 参考解 + 结转不吃 carry_cap → 红 5 条（F4_2/F4_4/F4_5/F4_7 + F6_5）49/54 |
| `mutants/m4_freeze_ignored` | 参考解 + 冻结不校验扣减 → 红 4 条（F5_2/F5_3/F5_4 + F2_7）50/54 |
| `mutants/m5_summary_period` | 参考解 + used_period 不跨周期归零 → 红 1 条（F6_4）53/54 |
| `04_verifier/verifier.py` | 验收器单入口 `--target`，54 条断言（R12 + F1..F6 39 + A3） |
| `04_verifier/rubric.md` | 断言↔AC 对照表、分组口径、判定方式、四态实测 |
| `04_verifier/run_matrix.py` | 四态矩阵一把跑，写 `evidence/verify_*.txt` + `evidence/mutant_matrix.txt` |
| `evidence/` | 原始验收输出（头三行 `# date`/`# target`/`# exit_code`）+ 矩阵 + 环境 + 清单 |
| `05_license/` | MIT 全文 + 来源说明（全自建、零第三方依赖、无凭据） |
| `RIGHTS.md` / `SOURCES.md` | 权利授权声明（来源性质勾选）＋ 逐条来源映射 |
| `RUN_LOG.md` | 构建/复跑时间线、四态表、复跑命令、已知坑 |
| `PROVENANCE.md` | 来源与生成链（含不可手改约束） |
| `source-manifest.json` + `verify_sources.py` | 逐文件 SHA256 台账 + 重算校验（输出 `checked=N bad=0`） |
| `Dockerfile` / `.dockerignore` | 复跑镜像（golang + python3，判分产物写 `/srv/out`） |

## 快速开始

```bash
cd 02_starter
go build ./cmd/api && PORT=8080 ./api &            # 只要 Go 1.22+，无第三方依赖
curl -s localhost:8080/health                      # {"status":"ok"}
```

## 验收

```bash
python3 04_verifier/verifier.py --target 02_starter          # exit 1 · 24/54
python3 04_verifier/verifier.py --target 03_reference/tree   # exit 0 · 54/54
python3 04_verifier/verifier.py --target variants/alt_1      # exit 0 · 54/54
python3 04_verifier/run_matrix.py                            # 八目标矩阵，落 evidence/
```

验收器自己 `go build ./cmd/api`、随机空闲端口起进程、打 HTTP 断言后 kill，
**不依赖被测代码任何内部符号**；逻辑时钟用 `POST /v1/admin/clock` 注入，周期测试不 sleep。

## 许可

MIT（`05_license/LICENSE`）。全部代码自建，`go.mod` 无第三方依赖，业务数据由运行期请求合成，
不含真实生产数据与任何凭据。详见 `RIGHTS.md`、`SOURCES.md`、`05_license/来源说明.md`。
