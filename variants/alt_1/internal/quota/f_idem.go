package quota

import "sync"

// alt_1 变体：幂等表用一把全局互斥（而不是每键一把锁）串行化，
// 直接读/写 store 的幂等表；语义与参考解一致：同键同参回放 200，同键异参 409，失败不缓存。

var idemMu sync.Mutex

func (s *Service) WithIdem(key, fp string, fn func() (int, any, *APIError)) (int, any, *APIError) {
	if key == "" {
		return fn()
	}
	idemMu.Lock()
	defer idemMu.Unlock()

	if rec := s.st.IdemGet(key); rec != nil {
		if rec.Fingerprint != fp {
			return 0, nil, &APIError{
				Status: 409,
				Code:   "IDEM_CONFLICT",
				Reason: "Idempotency-Key reused with a different request payload",
			}
		}
		return 200, rec.Body, nil
	}
	status, body, aerr := fn()
	if aerr != nil {
		return 0, nil, aerr
	}
	s.st.IdemPut(key, &IdemRecord{Fingerprint: fp, Status: status, Body: body})
	return status, body, nil
}
