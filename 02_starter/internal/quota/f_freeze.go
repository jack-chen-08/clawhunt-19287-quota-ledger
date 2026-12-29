package quota

import "net/http"

// 现状（starter）：freeze/unfreeze 能切状态，但扣减路径不看状态 ——
// 冻结账户仍然可以 charge 成功。
// 待实现：冻结态拒绝扣减（409 ACCOUNT_FROZEN），入账不受影响，冻结/解冻幂等。

func checkFrozen(acc *Account) *APIError { return nil }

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
