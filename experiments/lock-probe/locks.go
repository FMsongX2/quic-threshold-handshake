package main

import (
	"math/rand/v2"
	"sync"
	"sync/atomic"
)

// tasLock is a test-and-set spinlock: every attempt writes the lock word.
type tasLock struct{ held atomic.Int32 }

func (l *tasLock) Lock() {
	for l.held.Swap(1) == 1 {
	}
}
func (l *tasLock) Unlock() { l.held.Store(0) }

// ttasLock is a test-and-test-and-set spinlock: it reads the lock word until
// it looks free and only then writes it.
type ttasLock struct{ held atomic.Int32 }

func (l *ttasLock) Lock() {
	for {
		for l.held.Load() == 1 {
		}
		if l.held.Swap(1) == 0 {
			return
		}
	}
}
func (l *ttasLock) Unlock() { l.held.Store(0) }

// backoffLock is ttas that, after losing the swap, idles for a random number
// of iterations and doubles the bound, as in the course homework. Go has no
// pause instruction to call, so an iteration reads a variable nobody writes.
type backoffLock struct{ held atomic.Int32 }

const (
	minBackoff = 1
	maxBackoff = 1024
)

var idle atomic.Uint32

func (l *backoffLock) Lock() {
	limit := uint32(minBackoff)
	for {
		for l.held.Load() == 1 {
		}
		if l.held.Swap(1) == 0 {
			return
		}
		for n := rand.Uint32N(limit) + 1; n > 0; n-- {
			idle.Load()
		}
		if limit < maxBackoff {
			limit *= 2
		}
	}
}
func (l *backoffLock) Unlock() { l.held.Store(0) }

// padded keeps consecutive locks of an array on different cache lines.
type padded[T any] struct {
	lock T
	_    [64]byte
}

func lockArray[T any, P interface {
	*T
	sync.Locker
}](n int, pad bool) []sync.Locker {
	out := make([]sync.Locker, n)
	if pad {
		backing := make([]padded[T], n)
		for i := range backing {
			out[i] = P(&backing[i].lock)
		}
		return out
	}
	backing := make([]T, n)
	for i := range backing {
		out[i] = P(&backing[i])
	}
	return out
}

// newLocks returns n locks of one kind laid out in one array, a cache line
// apart when pad is set and adjacent otherwise.
func newLocks(kind string, n int, pad bool) []sync.Locker {
	switch kind {
	case "mutex":
		return lockArray[sync.Mutex](n, pad)
	case "tas":
		return lockArray[tasLock](n, pad)
	case "ttas":
		return lockArray[ttasLock](n, pad)
	case "backoff":
		return lockArray[backoffLock](n, pad)
	}
	panic("unknown lock " + kind)
}

func newLock(kind string) sync.Locker { return newLocks(kind, 1, true)[0] }
