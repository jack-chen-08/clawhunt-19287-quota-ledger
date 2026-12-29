package quota

import "net/http"

// 新功能的额外路由注册。既有的 /health、/v1/accounts、/v1/credit、/v1/charge、
// /v1/ledger、/v1/admin/clock 在 http.go 里注册。

func registerFeatureRoutes(m *http.ServeMux, s *Server) {
	m.HandleFunc("POST /v1/charge:batch", s.chargeBatch)
	m.HandleFunc("POST /v1/accounts/{account_id}/freeze", s.freeze)
	m.HandleFunc("POST /v1/accounts/{account_id}/unfreeze", s.unfreeze)
	m.HandleFunc("GET /v1/accounts/{account_id}/summary", s.summary)
}
