package quota

import "net/http"

// 现状（starter）：批量扣减接口尚未实现（路由未注册）。
// 待实现：POST /v1/charge:batch —— 整批原子：任一账户不存在/冻结/余额不足则一条流水都不写。

type BatchItem struct {
	AccountID string `json:"account_id"`
	Units     int    `json:"units"`
}

type BatchReq struct {
	Items []BatchItem `json:"items"`
	Ref   string      `json:"ref"`
}

func (s *Service) ChargeBatch(req BatchReq) (map[string]any, *APIError) {
	return nil, &APIError{Status: 501, Code: "NOT_IMPLEMENTED", Reason: "batch charge is not implemented yet"}
}

func (s *Server) chargeBatch(w http.ResponseWriter, r *http.Request) {
	writeErr(w, &APIError{Status: 501, Code: "NOT_IMPLEMENTED", Reason: "batch charge is not implemented yet"})
}
