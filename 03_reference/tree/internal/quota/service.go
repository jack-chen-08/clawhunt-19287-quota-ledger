package quota

import (
	"math"
	"strconv"
	"strings"
)

// Service 是配额账本的业务层。既有能力：开户、查询、充值、单笔扣减、流水分页。
type Service struct {
	st *Store
}

func NewService() *Service { return &Service{st: NewStore()} }

func itoa(n int) string { return strconv.Itoa(n) }

func validID(id string) bool { return len(id) > 0 && len(id) <= 64 }

func periodIndexOf(acc *Account, now int64) int {
	if acc.PeriodLen <= 0 || now < acc.PeriodStart {
		return 0
	}
	return int((now - acc.PeriodStart) / int64(acc.PeriodLen))
}

func periodEndOf(acc *Account, now int64) int64 {
	if acc.PeriodLen <= 0 {
		return 0
	}
	return acc.PeriodStart + int64(periodIndexOf(acc, now)+1)*int64(acc.PeriodLen)
}

func (s *Service) periodOf(accountID string) int {
	acc := s.st.GetAccount(accountID)
	if acc == nil {
		return 0
	}
	return periodIndexOf(acc, s.st.Now())
}

// fingerprint 把一次写请求的关键参数规范化成幂等指纹。
func fingerprint(scope string, parts ...string) string {
	return scope + "|" + strings.Join(parts, "|")
}

func (s *Service) CreateAccount(req AccountReq) (map[string]any, *APIError) {
	if !validID(req.AccountID) {
		return nil, badArg("account_id must be 1..64 chars")
	}
	if req.QuotaLimit < 0 || req.CarryCap < 0 || req.PeriodLen < 0 {
		return nil, badArg("quota_limit/carry_cap/period_len must be >= 0")
	}
	plan := req.Plan
	if plan == "" {
		plan = "default"
	}
	acc := Account{
		AccountID:   req.AccountID,
		Plan:        plan,
		QuotaLimit:  req.QuotaLimit,
		CarryCap:    req.CarryCap,
		PeriodLen:   req.PeriodLen,
		PeriodStart: s.st.Now(),
		State:       "active",
	}
	if !s.st.PutAccount(acc) {
		return nil, &APIError{Status: 409, Code: "ACCOUNT_EXISTS", Reason: "account exists: " + req.AccountID, AccountID: req.AccountID}
	}
	if req.QuotaLimit > 0 {
		s.st.Append(req.AccountID, "credit", req.QuotaLimit, req.QuotaLimit, "opening-grant", 0)
	}
	return s.accountView(req.AccountID)
}

func (s *Service) accountView(id string) (map[string]any, *APIError) {
	acc := s.st.GetAccount(id)
	if acc == nil {
		return nil, notFoundAccount(id)
	}
	now := s.st.Now()
	return map[string]any{
		"account_id":   acc.AccountID,
		"plan":         acc.Plan,
		"quota_limit":  acc.QuotaLimit,
		"carry_cap":    acc.CarryCap,
		"period_len":   acc.PeriodLen,
		"period_start": acc.PeriodStart,
		"state":        acc.State,
		"balance":      s.st.Balance(id),
		"period_index": periodIndexOf(acc, now),
		"period_end":   periodEndOf(acc, now),
	}, nil
}

// GetAccount 读取账户视图；读取前先把周期结算到当前时刻。
func (s *Service) GetAccount(id string) (map[string]any, *APIError) {
	s.settle(id)
	return s.accountView(id)
}

func checkUnits(units int) *APIError {
	if units <= 0 {
		return badArg("units must be a positive integer")
	}
	return nil
}

// Credit 入账（不受冻结状态限制）。
func (s *Service) Credit(accountID string, units int, ref string) (*Entry, *APIError) {
	if e := checkUnits(units); e != nil {
		return nil, e
	}
	if !validID(accountID) {
		return nil, badArg("account_id must be 1..64 chars")
	}
	var entry *Entry
	var aerr *APIError
	s.st.WithAccount(accountID, func() {
		s.settle(accountID)
		acc := s.st.GetAccount(accountID)
		if acc == nil {
			aerr = notFoundAccount(accountID)
			return
		}
		entry = s.st.Append(accountID, "credit", units, units, ref, periodIndexOf(acc, s.st.Now()))
	})
	return entry, aerr
}

// Charge 单笔扣减：结算 → 账户存在 → 未冻结 → 余额足够 → 落账。
func (s *Service) Charge(accountID string, units int, ref string) (*Entry, *APIError) {
	if e := checkUnits(units); e != nil {
		return nil, e
	}
	if !validID(accountID) {
		return nil, badArg("account_id must be 1..64 chars")
	}
	var entry *Entry
	var aerr *APIError
	s.st.WithAccount(accountID, func() {
		entry, aerr = s.chargeInner(accountID, units, ref)
	})
	return entry, aerr
}

func (s *Service) chargeInner(accountID string, units int, ref string) (*Entry, *APIError) {
	s.settle(accountID)
	acc := s.st.GetAccount(accountID)
	if acc == nil {
		return nil, notFoundAccount(accountID)
	}
	if e := checkFrozen(acc); e != nil {
		return nil, e
	}
	bal := s.st.Balance(accountID)
	if bal < units {
		return nil, &APIError{
			Status:    409,
			Code:      "INSUFFICIENT_FUNDS",
			Reason:    "balance " + itoa(bal) + " < " + itoa(units),
			AccountID: accountID,
		}
	}
	return s.st.Append(accountID, "charge", units, -units, ref, periodIndexOf(acc, s.st.Now())), nil
}

// LedgerQuery 是 GET /v1/ledger 的查询条件。
type LedgerQuery struct {
	AccountID string
	Type      string
	Page      int
	PageSize  int
}

func (s *Service) ListLedger(q LedgerQuery) (map[string]any, *APIError) {
	if !validID(q.AccountID) {
		return nil, badArg("account_id is required")
	}
	if q.Page < 1 || q.PageSize < 1 || q.PageSize > 50 {
		return nil, &APIError{Status: 400, Code: "INVALID_PAGINATION", Reason: "page must be >= 1 and page_size in 1..50"}
	}
	switch q.Type {
	case "", "credit", "charge", "rollover":
	default:
		return nil, badArg("unknown type filter: " + q.Type)
	}
	s.settle(q.AccountID)
	if acc := s.st.GetAccount(q.AccountID); acc == nil {
		return nil, notFoundAccount(q.AccountID)
	}
	all := s.st.Entries(q.AccountID)
	filtered := make([]Entry, 0, len(all))
	for _, e := range all {
		if q.Type == "" || e.Type == q.Type {
			filtered = append(filtered, e)
		}
	}
	total := len(filtered)
	pages := int(math.Ceil(float64(total) / float64(q.PageSize)))
	if pages == 0 {
		pages = 0
	}
	start := (q.Page - 1) * q.PageSize
	end := start + q.PageSize
	if start > total {
		start = total
	}
	if end > total {
		end = total
	}
	items := filtered[start:end]
	if items == nil {
		items = []Entry{}
	}
	return map[string]any{
		"items":     items,
		"total":     total,
		"page":      q.Page,
		"page_size": q.PageSize,
		"pages":     pages,
		"account_id": q.AccountID,
	}, nil
}
