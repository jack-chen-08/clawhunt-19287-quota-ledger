package quota

// 现状（starter）：周期字段被存储，但从不结算 —— 跨周期后余额不会重置，
// 也不会落 rollover 流水。
// 待实现：按逻辑时钟逐周期结算，每周期落一条 type=rollover 的流水（幂等，不重复落账）。

func (s *Service) settle(accountID string) {}
