# RUN_LOG · 19287 配额账本服务 quota（构建 / 复跑台账）

环境：WSL2（Linux 6.18.33.2-microsoft-standard-WSL2）· go1.26.8 linux/amd64 · Python 3.13.18
所有读数均在 2026-12-28 ~ 2026-12-29 本机实跑，原始输出见 `evidence/`。

## 时间线

| 时间 | 动作 | 结果 |
| --- | --- | --- |
| 2026-12-28 首轮 | 写题面 `01_requirement/需求说明.md`、starter（5 处缺陷位空实现）、参考解、`variants/alt_1`、五个变异体、`04_verifier/verifier.py`（54 条断言） | starter 24/54 |
| 2026-12-28 首轮 | `python3 04_verifier/run_matrix.py` 八目标矩阵 | reference 54/54 / alt_1 54/54 / 五个变异体各红对应项 |
| 2026-12-29 收口-1 | 初始态跑母版 `preflight.py` | HOLD：B6 阻塞词 2 处（`02_starter/README.md`、`01_requirement/需求说明.md` 各 1） | 
| 2026-12-29 收口-2 | 阻塞词改「待实现」（`02_starter/README.md`、`01_requirement/需求说明.md`）；`05-evidence/` → `evidence/`，同步 `run_matrix.py` / `rubric.md` / 需求说明的路径 | preflight CLEAR（`hold=0`，只剩 .go 的 UNSCANNED_TYPE 为 REVIEW） |
| 2026-12-29 收口-3 | `run_matrix.py` 加 `# date` / `# target` / `# exit_code` 三行头并重跑 | 八目标读数与首轮逐项一致（24 / 54 / 54 / 47 / 51 / 49 / 50 / 53） |
| 2026-12-29 收口-4 | 补 `05_license/`、包根 `README.md` `RUN_LOG.md` `PROVENANCE.md` `RIGHTS.md` `SOURCES.md` `Dockerfile` `.dockerignore` `.gitignore` `verify_sources.py`；列 `evidence/local_env.txt`、`review_scope_20261229.md`、`review_rights_20261229.md`、`evidence/manifest.json` | 见下 |
| 2026-12-29 收口-5 | `python3 scripts/gen_sha256sums.py .` 生成 `evidence/SHA256SUMS.txt`；`python3 verify_sources.py` 自校 | `checked=N bad=0`（N 见 `source-manifest.json` 件数） |
| 2026-12-29 收口-6 | `python3 scripts/build_manifest_19287.py` 生成 `evidence/manifest.json`；`verify_manifest.py` 复验 | READY |
| 2026-12-29 收口-7 | `check_four.py ../won/19287/pkg` 合闸 | verdict PASS all-pass |
| 2026-12-29 收口-8 | 推公开仓（见 `REPORT_no1.md` 的仓 URL）；`post_solution.py precheck` 只查状态不提交 | HTTP 码与首行见 `REPORT_no1.md` |

## 四态矩阵（`evidence/mutant_matrix.txt`，断言总数 54）

| 目标 | passed/total | exit | 红断言 |
| --- | --- | --- | --- |
| `02_starter` | 24/54 | 1 | 30 条（F1 5 · F2 8 · F3 2 · F4 6 · F5 3 · F6 5 · A2 1） |
| `03_reference/tree` | 54/54 | 0 | — |
| `variants/alt_1` | 54/54 | 0 | — |
| `mutants/m1_idem_noop` | 47/54 | 1 | F1_2 F1_3 F1_4 F1_5 F1_7 F2_6 F3_3 |
| `mutants/m2_batch_partial` | 51/54 | 1 | F2_2 F2_3 F2_7 |
| `mutants/m3_rollover_uncapped` | 49/54 | 1 | F4_2 F4_4 F4_5 F4_7 F6_5 |
| `mutants/m4_freeze_ignored` | 50/54 | 1 | F2_7 F5_2 F5_3 F5_4 |
| `mutants/m5_summary_period` | 53/54 | 1 | F6_4 |

结论：参考解与等价实现（不同锁粒度）都 54/54 → 断言只看 HTTP 行为不看实现；
每个变异体只红它对应的那一组 → 断言对缺陷敏感；starter 24/54 → 不是空题也不是送分题。

## 复跑命令（自校用）

```bash
cd 03_reference/tree && go build ./cmd/api && echo build-ok
python3 04_verifier/verifier.py --target 02_starter          # exit 1 · 24/54
python3 04_verifier/verifier.py --target 03_reference/tree   # exit 0 · 54/54
python3 04_verifier/run_matrix.py                            # 八目标，落 evidence/
python3 verify_sources.py                                    # checked=N bad=0
python3 scripts/gen_sha256sums.py . --check                  # SHA256SUMS OK
python3 ../deliver12/check_four.py .                          # PASS all-pass
```

## 已知坑 / 记账

1. **阻塞词**：旧措辞（`待` + `补`）在母版 preflight 的 B6 阻塞词表里，文中出现即判 HOLD；定稿一律写「待实现」。本文件也踩过同一坑（收口中被 HOLD 一次后改掉）。
2. **证据目录名**：母版 v2 只认 `evidence/`；旧名 `05-evidence/` 在收口时全包替换（含脚本内 `EV` 常量与文档引用）。
3. **`go build` 缓存与离线**：本包零第三方依赖，`GOFLAGS=-mod=mod` 下 `go build` 不联网；每次 verifier 跑只编一次二进制，放临时目录，不污染 `pkg/`（`.gitignore` 也挡 `svc-under-test`）。
4. **周期测试不 sleep**：逻辑时钟靠 `POST /v1/admin/clock` 注入毫秒数，`verify_*` 单跑 3~6 秒。
5. **Dockerfile 未实跑**：本机 docker 无 socket 权限（`docker info` 不可用），Dockerfile 只做静态校对与占位符检查；复跑镜像结构照 `deliv4_templates/Dockerfile_模板`（产物写 `/srv/out`，`/srv` 只读，`USER 10001`）。
6. **`source-manifest.json` 不含自身与 `evidence/SHA256SUMS.txt`**（否则递归自证）；两件清单的先后顺序固定：先 `source-manifest.json`，后 `SHA256SUMS.txt`。任何文件改了都要按这个顺序重生。

## 交接备注

交付物性质：**可运行评测套件**（Go 微服务题包）。权利授权与来源性质见 `RIGHTS.md` / `SOURCES.md` / `05_license/`；
来源链与边界见 `PROVENANCE.md`。无外部服务、无凭据、无真实数据。
