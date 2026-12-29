package quota

// 现状（starter）：Idempotency-Key 只是被接受，不做任何去重/冲突判定，
// 同一个 key 重放会重复落账。
// 待实现：同键同参重放返回 200 + 首次响应体；同键异参 409 IDEM_CONFLICT；失败响应不缓存。

func (s *Service) WithIdem(key, fp string, fn func() (int, any, *APIError)) (int, any, *APIError) {
	return fn()
}
