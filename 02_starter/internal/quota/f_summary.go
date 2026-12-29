package quota

import "net/http"

// 现状（starter）：账户汇总接口尚未实现（路由未注册）。
// 待实现：GET /v1/accounts/{account_id}/summary —— 余额、本期/累计用量、入账合计、
// rollover 条数、流水条数、周期序号与周期结束时刻。

func (s *Service) Summary(accountID string) (map[string]any, *APIError) {
	return nil, &APIError{Status: 501, Code: "NOT_IMPLEMENTED", Reason: "summary is not implemented yet"}
}

func (s *Server) summary(w http.ResponseWriter, r *http.Request) {
	writeErr(w, &APIError{Status: 501, Code: "NOT_IMPLEMENTED", Reason: "summary is not implemented yet"})
}
