package quota

import "sync"

// alt_1 变体：不用「按账户 id 分锁」，改用一个全局互斥把所有账户写操作串行化。
// 粒度粗但语义正确：并发扣减不会透支，批量整批落账仍原子。

var globalMu sync.Mutex

func (st *Store) GlobalLock()   { globalMu.Lock() }
func (st *Store) GlobalUnlock() { globalMu.Unlock() }

func (st *Store) WithAccount(id string, fn func()) {
	globalMu.Lock()
	defer globalMu.Unlock()
	fn()
}

func (st *Store) Acquire(id string) {}
func (st *Store) Release(id string) {}
