package main

import (
	"sync"
	"time"
)

// entry stands for the nonce record the signer keeps per commitment.
type entry struct{ hiding, binding [4]uint64 }

// table is the signer's nonce table reduced to its two operations: register
// a record under an identifier, and take it (look it up and remove it).
type table interface {
	register(id uint64, e *entry)
	take(id uint64) *entry
}

// lockedTable is a set of maps, each behind its own lock. With one stripe it
// is the table of the patched library.
type lockedTable struct {
	locks []sync.Locker
	maps  []map[uint64]*entry
	mask  uint64
}

func newLockedTable(kind string, stripes int, pad bool) *lockedTable {
	t := &lockedTable{locks: newLocks(kind, stripes, pad), maps: make([]map[uint64]*entry, stripes), mask: uint64(stripes - 1)}
	for i := range t.maps {
		t.maps[i] = make(map[uint64]*entry)
	}
	return t
}

func (t *lockedTable) register(id uint64, e *entry) {
	i := id & t.mask
	t.locks[i].Lock()
	t.maps[i][id] = e
	t.locks[i].Unlock()
}

func (t *lockedTable) take(id uint64) *entry {
	i := id & t.mask
	t.locks[i].Lock()
	e := t.maps[i][id]
	delete(t.maps[i], id)
	t.locks[i].Unlock()
	return e
}

// syncMapTable uses the standard library's concurrent map, whose
// LoadAndDelete is the atomic take.
type syncMapTable struct{ m sync.Map }

func (t *syncMapTable) register(id uint64, e *entry) { t.m.Store(id, e) }

func (t *syncMapTable) take(id uint64) *entry {
	if v, ok := t.m.LoadAndDelete(id); ok {
		return v.(*entry)
	}
	return nil
}

const stripes = 64

// runTable measures register-and-take pairs per second.
//
//	single          one map behind one lock
//	striped         64 maps, each behind its own lock on its own cache line
//	striped-packed  the same with the 64 lock words adjacent in memory
//	syncmap         sync.Map; the lock kind is ignored
//
// Identifiers are random, as the signer's are. Between register and take a
// worker spins for work, which stands for the group operations of a
// signature that touch no shared state.
func runTable(impl, lockKind string, threads int, work, duration time.Duration) result {
	var t table
	switch impl {
	case "single":
		t = newLockedTable(lockKind, 1, true)
	case "striped":
		t = newLockedTable(lockKind, stripes, true)
	case "striped-packed":
		t = newLockedTable(lockKind, stripes, false)
	case "syncmap":
		t = new(syncMapTable)
	default:
		panic("unknown table " + impl)
	}
	return measure(threads, duration, func(w int) func() {
		state := uint64(w) * 0xd1b54a32d192ed03
		e := new(entry)
		return func() {
			// splitmix64. The worker number goes into the top bits so that two workers never draw one identifier;
			// the stripe is chosen by the low bits.
			state += 0x9e3779b97f4a7c15
			id := state
			id = (id ^ (id >> 30)) * 0xbf58476d1ce4e5b9
			id = (id ^ (id >> 27)) * 0x94d049bb133111eb
			id ^= id >> 31
			id = id>>8 | uint64(w)<<56

			t.register(id, e)
			if work > 0 {
				for deadline := time.Now().Add(work); time.Now().Before(deadline); {
				}
			}
			if t.take(id) != e {
				panic("table lost a record")
			}
		}
	})
}
