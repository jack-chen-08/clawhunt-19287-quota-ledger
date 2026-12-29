# quota — 初始 workspace（pid 19287）

Go 1.22，标准库 only，无外部依赖。

## 跑起来

```bash
go build -o /tmp/quota ./cmd/api
PORT=8080 /tmp/quota            # 默认 8080
curl -s localhost:8080/health   # {"status":"ok"}
```

## 已有能力（已实现，别弄坏）

- `GET /health`
- `POST /v1/accounts`（建户 + 开账流水 `credit/opening-grant`；重复 id → 409 `ACCOUNT_EXISTS`）
- `GET /v1/accounts/{id}`（账户视图：balance / period_index / period_end）
- `POST /v1/credit`、`POST /v1/charge`（落流水、余额不足 409 `INSUFFICIENT_FUNDS`）
- `GET /v1/ledger`（分页 + `type` 过滤）
- 统一错误体 `{"code","reason"}`；未知路由 404 `NOT_FOUND`
- `POST /v1/admin/clock`（逻辑时钟注入，测试用）

## 待实现缺陷清单（这就是本题要做的活）

1. `f_lock.go`：锁是空实现 → 并发扣减会透支（余额变负）。
2. `f_idem.go`：没有幂等 → 同 `Idempotency-Key` 重放会重复落账，也没有同键异参 409。
3. `f_rollover.go`：没有周期结算 → 跨周期不落 `rollover` 流水、余额不按
   `quota_limit + min(余额, carry_cap)` 重置。
4. `f_freeze.go`：freeze/unfreeze 能切状态，但扣减路径不校验冻结态。
5. `f_batch.go` 与 `f_routes.go`：`POST /v1/charge:batch`、`GET /v1/accounts/{id}/summary`
   两个接口没实现、也没注册路由。
6. `f_summary.go`：汇总口径（`used_period` 要按当前周期归零）未实现。

## 题意与契约

见 `../01_requirement/需求说明.md`（逐字段、逐错误码、逐语义）。

## 自验

```bash
python3 ../04_verifier/verifier.py --target .     # 初始应 exit 1（24/54）
```
