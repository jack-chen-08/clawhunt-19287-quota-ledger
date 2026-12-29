package quota

// F4 周期重置（rollover）：账户带 period_len 时，按逻辑时钟逐周期结算。
// 每跨一个周期落一条 type=rollover 的流水：
//   units        = 结转进本周期的余额 min(上期末余额, carry_cap)
//   balance_after= quota_limit + units
//   delta        = balance_after - 上期末余额
//   period       = 该周期序号（从 1 开始）
// 结算按周期号推进（acc.Settled），重复读取不会重复落账。

func (s *Service) settle(accountID string) {
	s.st.settleMu.Lock()
	defer s.st.settleMu.Unlock()

	acc := s.st.GetAccount(accountID)
	if acc == nil || acc.PeriodLen <= 0 {
		return
	}
	target := periodIndexOf(acc, s.st.Now())
	for acc.Settled < target {
		p := acc.Settled + 1
		raw := s.st.Balance(accountID)
		carry := raw
		if carry < 0 {
			carry = 0
		}
		if carry > acc.CarryCap {
			carry = acc.CarryCap
		}
		newBal := acc.QuotaLimit + carry
		s.st.Append(accountID, "rollover", carry, newBal-raw, "period-"+itoa(p), p)
		s.st.SetSettled(accountID, p)
		acc.Settled = p
	}
}
