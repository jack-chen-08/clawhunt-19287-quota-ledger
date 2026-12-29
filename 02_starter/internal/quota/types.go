package quota

// Entry 是配额流水的一条记录。balance_after 为该条落账后的账户余额。
type Entry struct {
	EntryID      string `json:"entry_id"`
	Seq          int    `json:"seq"`
	AccountID    string `json:"account_id"`
	Type         string `json:"type"`
	Units        int    `json:"units"`
	Delta        int    `json:"delta"`
	Ref          string `json:"ref"`
	BalanceAfter int    `json:"balance_after"`
	Period       int    `json:"period"`
}

// Account 是配额账户。Settled 记录已结算到的周期号（0 表示未跨周期）。
type Account struct {
	AccountID   string `json:"account_id"`
	Plan        string `json:"plan"`
	QuotaLimit  int    `json:"quota_limit"`
	CarryCap    int    `json:"carry_cap"`
	PeriodLen   int    `json:"period_len"`
	PeriodStart int64  `json:"period_start"`
	State       string `json:"state"`
	Settled     int    `json:"-"`
}

// APIError 是统一错误体：{"code":..., "reason":...}（可带 account_id）。
type APIError struct {
	Status    int    `json:"-"`
	Code      string `json:"code"`
	Reason    string `json:"reason"`
	AccountID string `json:"account_id,omitempty"`
}

func badArg(reason string) *APIError {
	return &APIError{Status: 400, Code: "BAD_ARG", Reason: reason}
}

func notFoundAccount(id string) *APIError {
	return &APIError{Status: 404, Code: "ACCOUNT_NOT_FOUND", Reason: "account not found: " + id, AccountID: id}
}

// IdemRecord 是幂等键对应的首次成功响应。
type IdemRecord struct {
	Fingerprint string
	Status      int
	Body        any
}

// AccountReq 是 POST /v1/accounts 的请求体。
type AccountReq struct {
	AccountID  string `json:"account_id"`
	Plan       string `json:"plan"`
	QuotaLimit int    `json:"quota_limit"`
	CarryCap   int    `json:"carry_cap"`
	PeriodLen  int    `json:"period_len"`
}

// ChargeReq 是 /v1/credit 与 /v1/charge 的请求体。
type ChargeReq struct {
	AccountID string `json:"account_id"`
	Units     int    `json:"units"`
	Ref       string `json:"ref"`
}
