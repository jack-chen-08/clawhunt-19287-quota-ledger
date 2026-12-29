package quota

// F1 幂等：Idempotency-Key → 首次成功响应记录。
// 同键同参重放返回 200 + 首次响应体（不重复落账）；同键异参 → 409 IDEM_CONFLICT；
// 失败响应（非 2xx）不缓存，重试可以重新执行。

func (s *Service) WithIdem(key, fp string, fn func() (int, any, *APIError)) (int, any, *APIError) {
	if key == "" {
		return fn()
	}
	mu := s.st.IdemLock(key)
	mu.Lock()
	defer mu.Unlock()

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
