package quota

// 现状（starter）：账户读写没有互斥，Charge 里「读余额 → 判定 → 落账」
// 之间没有原子性，并发扣减同一账户会透支。
// 待实现：按账户 id 串行化（或在存储层做原子校验）。

func (st *Store) WithAccount(id string, fn func()) {
	fn()
}

func (st *Store) Acquire(id string) {}

func (st *Store) Release(id string) {}
