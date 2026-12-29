# 来源说明（SOURCES.md · pid 19287 · 配额账本服务 quota）

来源性质只在 `RIGHTS.md` 勾一次（本单勾 **B 本单原创合成**），本文件只写「哪句话从哪来」的对应关系。

## 位置映射（四件在仓根，01–05 编号不动）

| 本文件提到 | 本包实际位置 |
|---|---|
| 需求原文 | `01_requirement/需求说明.md` |
| 验收清单（AC 表） | `01_requirement/需求说明.md` 第 5 节「验收标准」 |
| starter | `02_starter/` |
| 参考解 | `03_reference/tree/` |
| 等价实现 | `variants/alt_1/` |
| 变异体 | `mutants/m1_idem_noop` … `mutants/m5_summary_period` |
| 评测脚本 | `04_verifier/`（`verifier.py` / `run_matrix.py` / `rubric.md`） |
| 权属 / 版权 | `RIGHTS.md`（包根）＋ `05_license/`（`LICENSE`、`来源说明.md`） |
| 证据 | `evidence/` |

## 需求逐条来源

| 需求原文（AC 片段） | 出处类型 | 具体来源（文件 / 依据） |
|---|---|---|
| 「一道完整的 Go 微服务·功能开发题：任务说明、初始 workspace、参考解、verifier 齐全」 | 客户原需求 | ClawHunt 订单 19287 的 acceptance_criteria 第 1 条；落点 `01_requirement/需求说明.md`、`02_starter/`、`03_reference/tree/`、`04_verifier/` |
| 「环境能独立启动并稳定复现」 | 客户原需求 | acceptance_criteria 第 2 条；实测 `evidence/verify_*.txt` 头部 `# date/# target/# exit_code`，环境记录 `evidence/local_env.txt` |
| 「verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查」 | 客户原需求 | acceptance_criteria 第 3 条；`04_verifier/rubric.md` 分组表（R 回归 12 条 + F1–F6 47 条 + A 反规避 3 条） |
| 「不完整实现与规避测试不通过；不同正确实现均通过」 | 客户原需求 | acceptance_criteria 第 4 条；`evidence/mutant_matrix.txt`（starter 24/54、五个变异体各红对应条目、参考解与 `variants/alt_1` 均 54/54） |
| 「附来源与授权说明」 | 客户原需求 | acceptance_criteria 第 5 条；本文件 ＋ `RIGHTS.md` ＋ `05_license/` |
| HTTP 契约（`/v1/accounts`、`/v1/charge`、`/v1/accounts/{id}/summary`、`/v1/admin/clock` 等） | 自拟设计 | `01_requirement/需求说明.md` 第 3 节契约表；实现见 `03_reference/tree/internal/quota/http.go` |
| 54 条断言编号（R*、F1_*…F6_*、A*） | 自拟设计 | `04_verifier/verifier.py` 与 `rubric.md` 对照表 |

## 素材与数据

| 文件/目录 | 性质 | 来源 | 是否合成 |
|---|---|---|---|
| `02_starter/**` | 起始代码（含 5 处缺陷位） | 本团队原创 | 是 |
| `03_reference/tree/**` | 参考实现 | 本团队原创 | 是 |
| `variants/alt_1/**` | 等价实现（全局互斥口径） | 本团队原创 | 是 |
| `mutants/m1..m5/**` | 变异体（参考解 + 换回一处 starter 缺陷） | 本团队原创 | 是 |
| `04_verifier/**` | 评测脚本与评分口径 | 本团队原创（独立于参考解设计，只看 HTTP 行为） | 是 |
| 业务数据 | 无静态数据文件；运行期请求合成（虚构租户 id） | 本团队合成 | 是 |

## 第三方内容

第三方内容 **0 项**。

- 依赖：Go 标准库 + Python 3 标准库，运行与验收均不联网、无包管理器安装步骤。
- 完整哈希清单：`evidence/SHA256SUMS.txt`，可用 `python3 scripts/gen_sha256sums.py . --check` 复验。
- 来源性质结论：见同目录 `RIGHTS.md` 的 A/B 勾选块（不在此重复表述）。
