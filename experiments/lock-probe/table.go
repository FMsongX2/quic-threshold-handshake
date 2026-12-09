package main

import (
	"sync"
	"sync/atomic"
	"time"
)

// entry stands for the nonce record the signer keeps per commitment.
type entry struct{ hiding, binding [4]uint64 }

// table is the signer's nonce table reduced to its two operations: register
// a record and get its identifier, and take the record (look it up and remove
// it). A table may use the identifier the caller proposes or choose its own.
type table interface {
	register(proposed uint64, e *entry) uint64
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

func (t *lockedTable) register(id uint64, e *entry) uint64 {
	i := id & t.mask
	t.locks[i].Lock()
	t.maps[i][id] = e
	t.locks[i].Unlock()
	return id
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

func (t *syncMapTable) register(id uint64, e *entry) uint64 {
	t.m.Store(id, e)
	return id
}

func (t *syncMapTable) take(id uint64) *entry {
	if v, ok := t.m.LoadAndDelete(id); ok {
		return v.(*entry)
	}
	return nil
}

// slotTable is the table of the fastfrost signer: no lock and no map.
// Identifiers are consecutive numbers, and number i owns slot i modulo the
// table size until that many newer numbers were given out; after that the
// record has expired. A slot holds the number shifted left by one, plus one
// once the record was taken or while the slot is being rewritten; take is one
// compare-and-swap.
//
// With blocks a thread takes 64 numbers from the counter at once and hands
// them out itself, as the fastfrost signer does. Without, the counter is a
// word every register call writes.
type slotTable struct {
	next   atomic.Uint64
	_      [56]byte
	slots  []tableSlot
	mask   uint64
	blocks *sync.Pool
}

type tableSlot struct {
	state atomic.Uint64
	entry atomic.Pointer[entry]
}

type idBlock struct{ next, end uint64 }

const idBlockSize = 64

func newSlotTable(size int, blocks bool) *slotTable {
	t := &slotTable{slots: make([]tableSlot, size), mask: uint64(size - 1)}
	if blocks {
		t.blocks = new(sync.Pool)
	}
	return t
}

func (t *slotTable) newID() uint64 {
	if t.blocks == nil {
		return t.next.Add(1)
	}
	block, _ := t.blocks.Get().(*idBlock)
	if block == nil {
		block = new(idBlock)
	}
	if block.next == block.end || t.next.Load()-block.end >= (t.mask+1)/4 {
		block.end = t.next.Add(idBlockSize)
		block.next = block.end - idBlockSize
	}
	block.next++
	id := block.next
	t.blocks.Put(block)
	return id
}

func (t *slotTable) register(_ uint64, e *entry) uint64 {
	id := t.newID()
	slot := &t.slots[id&t.mask]
	// The state leaves the older number before the record changes, so a take
	// of the older number that read the record cannot succeed afterwards.
	slot.state.Store(id<<1 | 1)
	slot.entry.Store(e)
	slot.state.Store(id << 1)
	return id
}

// take returns nil when the record was taken before or has expired.
func (t *slotTable) take(id uint64) *entry {
	slot := &t.slots[id&t.mask]
	e := slot.entry.Load()
	if !slot.state.CompareAndSwap(id<<1, id<<1|1) {
		return nil
	}
	return e
}

const (
	stripes   = 64
	slotCount = 1 << 18
)

// runTable measures register-and-take pairs per second.
//
//	single          one map behind one lock
//	striped         64 maps, each behind its own lock on its own cache line
//	striped-packed  the same with the 64 lock words adjacent in memory
//	syncmap         sync.Map; the lock kind is ignored
//	slots           the slot array of the fastfrost signer, with identifiers
//	                handed out in blocks; the lock kind is ignored
//	slots-counter   the slot array with every identifier taken from one
//	                shared counter
//
// Proposed identifiers are random, as the library's are. Between register and
// take a worker spins for work, which stands for the group operations of a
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
	case "slots":
		t = newSlotTable(slotCount, true)
	case "slots-counter":
		t = newSlotTable(slotCount, false)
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

			for {
				id = t.register(id, e)
				if work > 0 {
					for deadline := time.Now().Add(work); time.Now().Before(deadline); {
					}
				}
				taken := t.take(id)
				if taken == e {
					return
				}
				if taken != nil || (impl != "slots" && impl != "slots-counter") {
					panic("table lost a record")
				}
				// The worker was held up until the slot table gave the slot to a newer record. The pair is
				// made again and counted once.
			}
		}
	})
}
