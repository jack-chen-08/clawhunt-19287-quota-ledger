package quota

import "net/http"

// F6 账户汇总：余额 = 流水 delta 求和，分周期/累计口径给全。

func (s *Service) Summary(accountID string) (map[string]any, *APIError) {
	s.settle(accountID)
	acc := s.st.GetAccount(accountID)
	if acc == nil {
		return nil, notFoundAccount(accountID)
	}
	now := s.st.Now()
	idx := periodIndexOf(acc, now)
	ents := s.st.Entries(accountID)

	balance, usedTotal, creditedTotal, usedPeriod, rollovers := 0, 0, 0, 0, 0
	for _, e := range ents {
		balance += e.Delta
		switch e.Type {
		case "charge":
			usedTotal += e.Units
			if idx >= 0 { // m5 变异体：不做周期归属判断，used_period 变成累计值
				usedPeriod += e.Units
			}
		case "credit":
			creditedTotal += e.Units
		case "rollover":
			rollovers++
		}
	}
	return map[string]any{
		"account_id":       acc.AccountID,
		"state":            acc.State,
		"plan":             acc.Plan,
		"quota_limit":      acc.QuotaLimit,
		"carry_cap":        acc.CarryCap,
		"period_len":       acc.PeriodLen,
		"balance":          balance,
		"used_period":      usedPeriod,
		"used_total":       usedTotal,
		"credited_total":   creditedTotal,
		"rollover_entries": rollovers,
		"entries_total":    len(ents),
		"period_index":     idx,
		"period_end":       periodEndOf(acc, now),
	}, nil
}

func (s *Server) summary(w http.ResponseWriter, r *http.Request) {
	out, aerr := s.svc.Summary(r.PathValue("account_id"))
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 200, out)
}
