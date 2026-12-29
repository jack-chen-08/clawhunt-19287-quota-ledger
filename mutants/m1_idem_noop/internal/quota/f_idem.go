package quota

// m1 变异体：去掉幂等去重，每次请求都直接执行（重复扣款 / 冲突检测消失）。

func (s *Service) WithIdem(key, fp string, fn func() (int, any, *APIError)) (int, any, *APIError) {
	return fn()
}
