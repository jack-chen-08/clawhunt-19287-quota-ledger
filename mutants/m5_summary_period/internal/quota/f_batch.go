package quota

import (
	"net/http"
	"sort"
)

// F2 原子批量扣减：POST /v1/charge:batch
// 整批校验通过（账户存在 / 未冻结 / 余额足够）才落账；任一项不满足则一条流水都不写。

type BatchItem struct {
	AccountID string `json:"account_id"`
	Units     int    `json:"units"`
}

type BatchReq struct {
	Items []BatchItem `json:"items"`
	Ref   string      `json:"ref"`
}

func (s *Service) ChargeBatch(req BatchReq) (map[string]any, *APIError) {
	if len(req.Items) == 0 {
		return nil, badArg("items must not be empty")
	}
	seen := map[string]bool{}
	for _, it := range req.Items {
		if !validID(it.AccountID) {
			return nil, badArg("account_id must be 1..64 chars")
		}
		if it.Units <= 0 {
			return nil, badArg("units must be a positive integer")
		}
		if seen[it.AccountID] {
			return nil, badArg("duplicate account_id in batch: " + it.AccountID)
		}
		seen[it.AccountID] = true
	}

	ids := make([]string, 0, len(req.Items))
	for _, it := range req.Items {
		ids = append(ids, it.AccountID)
	}
	sort.Strings(ids)
	for _, id := range ids {
		s.st.Acquire(id)
	}
	defer func() {
		for i := len(ids) - 1; i >= 0; i-- {
			s.st.Release(ids[i])
		}
	}()

	for _, it := range req.Items {
		s.settle(it.AccountID)
	}

	// 校验阶段：全部通过才继续，任何失败都不落账。
	for _, it := range req.Items {
		acc := s.st.GetAccount(it.AccountID)
		if acc == nil {
			return nil, notFoundAccount(it.AccountID)
		}
		if e := checkFrozen(acc); e != nil {
			return nil, e
		}
		if bal := s.st.Balance(it.AccountID); bal < it.Units {
			return nil, &APIError{
				Status:    409,
				Code:      "INSUFFICIENT_FUNDS",
				Reason:    "balance " + itoa(bal) + " < " + itoa(it.Units),
				AccountID: it.AccountID,
			}
		}
	}

	// 执行阶段。
	entries := make([]*Entry, 0, len(req.Items))
	balances := map[string]int{}
	for _, it := range req.Items {
		acc := s.st.GetAccount(it.AccountID)
		period := 0
		if acc != nil {
			period = periodIndexOf(acc, s.st.Now())
		}
		e := s.st.Append(it.AccountID, "charge", it.Units, -it.Units, req.Ref, period)
		entries = append(entries, e)
		balances[it.AccountID] = e.BalanceAfter
	}
	return map[string]any{
		"batch_id": s.st.NextBatchID(),
		"entries":  entries,
		"balances": balances,
	}, nil
}

func (s *Server) chargeBatch(w http.ResponseWriter, r *http.Request) {
	key, ke := idemKey(r)
	if ke != nil {
		writeErr(w, ke)
		return
	}
	var req BatchReq
	if e := decode(r, &req); e != nil {
		writeErr(w, e)
		return
	}
	parts := make([]string, 0, len(req.Items)+1)
	parts = append(parts, req.Ref)
	for _, it := range req.Items {
		parts = append(parts, it.AccountID+"="+itoa(it.Units))
	}
	fp := fingerprint("batch", parts...)
	status, body, aerr := s.svc.WithIdem(key, fp, func() (int, any, *APIError) {
		out, err := s.svc.ChargeBatch(req)
		if err != nil {
			return 0, nil, err
		}
		return 201, out, nil
	})
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, status, body)
}
