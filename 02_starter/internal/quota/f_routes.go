package quota

import "net/http"

// 既有能力路由（starter）：冻结/解冻。批量与汇总的路由待新增。

func registerFeatureRoutes(m *http.ServeMux, s *Server) {
	m.HandleFunc("POST /v1/accounts/{account_id}/freeze", s.freeze)
	m.HandleFunc("POST /v1/accounts/{account_id}/unfreeze", s.unfreeze)
}
