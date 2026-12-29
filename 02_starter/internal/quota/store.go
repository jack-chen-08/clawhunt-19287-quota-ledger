package quota

import (
	"fmt"
	"sync"
	"time"
)

// Store 是进程内存储：账户表 + 追加式流水表 + 逻辑时钟 + 幂等表。
// 所有字段访问都由 mu 或各自的分锁保护，避免 map 并发写 panic。
type Store struct {
	mu        sync.Mutex
	accounts  map[string]*Account
	entries   []*Entry
	byAccount map[string][]*Entry
	nextSeq   int
	batchSeq  int

	clockMu   sync.Mutex
	clockUnix int64

	locksMu   sync.Mutex
	acctLocks map[string]*sync.Mutex

	idemMu    sync.Mutex
	idem      map[string]*IdemRecord
	idemLocks map[string]*sync.Mutex

	settleMu sync.Mutex
}

func NewStore() *Store {
	return &Store{
		accounts:  map[string]*Account{},
		byAccount: map[string][]*Entry{},
		acctLocks: map[string]*sync.Mutex{},
		idem:      map[string]*IdemRecord{},
		idemLocks: map[string]*sync.Mutex{},
	}
}

// Now 返回逻辑时钟（未设置时取系统时间，单位秒）。
func (st *Store) Now() int64 {
	st.clockMu.Lock()
	v := st.clockUnix
	st.clockMu.Unlock()
	if v > 0 {
		return v
	}
	return time.Now().Unix()
}

func (st *Store) SetClock(v int64) {
	st.clockMu.Lock()
	st.clockUnix = v
	st.clockMu.Unlock()
}

func (st *Store) GetAccount(id string) *Account {
	st.mu.Lock()
	defer st.mu.Unlock()
	a, ok := st.accounts[id]
	if !ok {
		return nil
	}
	cp := *a
	return &cp
}

func (st *Store) PutAccount(a Account) bool {
	st.mu.Lock()
	defer st.mu.Unlock()
	if _, ok := st.accounts[a.AccountID]; ok {
		return false
	}
	cp := a
	cp.Settled = 0
	st.accounts[a.AccountID] = &cp
	st.byAccount[a.AccountID] = []*Entry{}
	return true
}

func (st *Store) UpdateAccount(id string, fn func(a *Account)) {
	st.mu.Lock()
	defer st.mu.Unlock()
	if a, ok := st.accounts[id]; ok {
		fn(a)
	}
}

func (st *Store) SetState(id, state string) {
	st.UpdateAccount(id, func(a *Account) { a.State = state })
}

func (st *Store) SetSettled(id string, p int) {
	st.UpdateAccount(id, func(a *Account) { a.Settled = p })
}

// Append 追加一条流水，返回带 seq 与 balance_after 的条目。
func (st *Store) Append(accountID, typ string, units, delta int, ref string, period int) *Entry {
	st.mu.Lock()
	defer st.mu.Unlock()
	st.nextSeq++
	e := &Entry{
		EntryID:   fmt.Sprintf("e-%06d", st.nextSeq),
		Seq:       st.nextSeq,
		AccountID: accountID,
		Type:      typ,
		Units:     units,
		Delta:     delta,
		Ref:       ref,
		Period:    period,
	}
	bal := 0
	for _, old := range st.byAccount[accountID] {
		bal += old.Delta
	}
	e.BalanceAfter = bal + delta
	st.entries = append(st.entries, e)
	st.byAccount[accountID] = append(st.byAccount[accountID], e)
	cp := *e
	return &cp
}

func (st *Store) Balance(id string) int {
	st.mu.Lock()
	defer st.mu.Unlock()
	bal := 0
	for _, e := range st.byAccount[id] {
		bal += e.Delta
	}
	return bal
}

// Entries 返回某账户全部流水的副本（按 seq 升序）。
func (st *Store) Entries(id string) []Entry {
	st.mu.Lock()
	defer st.mu.Unlock()
	out := make([]Entry, 0, len(st.byAccount[id]))
	for _, e := range st.byAccount[id] {
		out = append(out, *e)
	}
	return out
}

func (st *Store) NextBatchID() string {
	st.mu.Lock()
	defer st.mu.Unlock()
	st.batchSeq++
	return fmt.Sprintf("b-%06d", st.batchSeq)
}

// IdemLock 返回某个幂等键专属的互斥锁（同键并发重放串行化）。
func (st *Store) IdemLock(key string) *sync.Mutex {
	st.idemMu.Lock()
	defer st.idemMu.Unlock()
	if m, ok := st.idemLocks[key]; ok {
		return m
	}
	m := &sync.Mutex{}
	st.idemLocks[key] = m
	return m
}

func (st *Store) IdemGet(key string) *IdemRecord {
	st.idemMu.Lock()
	defer st.idemMu.Unlock()
	if rec, ok := st.idem[key]; ok {
		return rec
	}
	return nil
}

func (st *Store) IdemPut(key string, rec *IdemRecord) {
	st.idemMu.Lock()
	defer st.idemMu.Unlock()
	st.idem[key] = rec
}
