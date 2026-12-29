package quota

import "sync"

// F3 并发安全：按账户 id 分配互斥锁，扣减/入账/批量在锁内完成「读余额 → 判定 → 落账」。
// 批量会按 id 升序逐个 Acquire，避免交叉持锁死锁。

func (st *Store) lockFor(id string) *sync.Mutex {
	st.locksMu.Lock()
	defer st.locksMu.Unlock()
	if m, ok := st.acctLocks[id]; ok {
		return m
	}
	m := &sync.Mutex{}
	st.acctLocks[id] = m
	return m
}

func (st *Store) WithAccount(id string, fn func()) {
	m := st.lockFor(id)
	m.Lock()
	defer m.Unlock()
	fn()
}

func (st *Store) Acquire(id string) { st.lockFor(id).Lock() }

func (st *Store) Release(id string) { st.lockFor(id).Unlock() }
