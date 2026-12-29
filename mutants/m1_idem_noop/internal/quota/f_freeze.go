package quota

import "net/http"

// F5 冻结语义：冻结态拒绝扣减（单笔与批量），但仍允许入账；
// freeze/unfreeze 本身是幂等的状态切换。

func checkFrozen(acc *Account) *APIError {
	if acc != nil && acc.State == "frozen" {
		return &APIError{
			Status:    409,
			Code:      "ACCOUNT_FROZEN",
			Reason:    "account is frozen: " + acc.AccountID,
			AccountID: acc.AccountID,
		}
	}
	return nil
}

func (s *Service) Freeze(accountID string) (map[string]any, *APIError) {
	acc := s.st.GetAccount(accountID)
	if acc == nil {
		return nil, notFoundAccount(accountID)
	}
	s.st.SetState(accountID, "frozen")
	return map[string]any{"account_id": accountID, "state": "frozen"}, nil
}

func (s *Service) Unfreeze(accountID string) (map[string]any, *APIError) {
	acc := s.st.GetAccount(accountID)
	if acc == nil {
		return nil, notFoundAccount(accountID)
	}
	s.st.SetState(accountID, "active")
	return map[string]any{"account_id": accountID, "state": "active"}, nil
}

func (s *Server) freeze(w http.ResponseWriter, r *http.Request) {
	out, aerr := s.svc.Freeze(r.PathValue("account_id"))
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 200, out)
}

func (s *Server) unfreeze(w http.ResponseWriter, r *http.Request) {
	out, aerr := s.svc.Unfreeze(r.PathValue("account_id"))
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 200, out)
}
