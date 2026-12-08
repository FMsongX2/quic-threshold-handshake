// Command bench measures how many FROST signatures one signer answers per
// second when several threads call it, under different locking schemes.
//
// One signature costs the signer one Commit and one Sign, as in the signer
// service. Every worker runs that pair in a loop for a fixed time.
//
//	coarse  one lock around every library call (the signer service today)
//	fine    no outer lock; the library guards only its nonce table
//
// The lock is sync.Mutex, a test-and-set spinlock (tas), a
// test-and-test-and-set spinlock (ttas) or ttas with exponential backoff.
package main

import (
	"flag"
	"fmt"
	"math/rand/v2"
	"os"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/bytemare/frost"
	"github.com/bytemare/frost/debug"
)

type tasLock struct{ held atomic.Int32 }

func (l *tasLock) Lock() {
	for l.held.Swap(1) == 1 {
	}
}
func (l *tasLock) Unlock() { l.held.Store(0) }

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

// backoffLock is ttas that sleeps a random time after losing the swap and
// doubles the bound each time, as in the course's BackoffLock.
type backoffLock struct{ held atomic.Int32 }

const (
	minBackoff = time.Microsecond
	maxBackoff = time.Millisecond
)

func (l *backoffLock) Lock() {
	limit := minBackoff
	for {
		for l.held.Load() == 1 {
		}
		if l.held.Swap(1) == 0 {
			return
		}
		time.Sleep(time.Duration(rand.Int64N(int64(limit)) + 1))
		if limit < maxBackoff {
			limit *= 2
		}
	}
}
func (l *backoffLock) Unlock() { l.held.Store(0) }

func newLock(kind string) sync.Locker {
	switch kind {
	case "mutex":
		return new(sync.Mutex)
	case "tas":
		return new(tasLock)
	case "ttas":
		return new(ttasLock)
	case "backoff":
		return new(backoffLock)
	}
	panic("unknown lock " + kind)
}

type noLock struct{}

func (noLock) Lock()   {}
func (noLock) Unlock() {}

func cpuSeconds() float64 {
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err != nil {
		panic(err)
	}
	seconds := func(tv syscall.Timeval) float64 { return float64(tv.Sec) + float64(tv.Usec)/1e6 }
	return seconds(usage.Utime) + seconds(usage.Stime)
}

type party struct {
	conf    *frost.Configuration
	signers []*frost.Signer
}

func deal() party {
	const suite = frost.Ed25519
	shares, verificationKey, _ := debug.TrustedDealerKeygen(suite, nil, 2, 2)
	conf := &frost.Configuration{
		Ciphersuite:     suite,
		Threshold:       2,
		MaxSigners:      2,
		VerificationKey: verificationKey,
	}
	for _, share := range shares {
		conf.SignerPublicKeyShares = append(conf.SignerPublicKeyShares, share.PublicKeyShare())
	}
	if err := conf.Init(); err != nil {
		panic(err)
	}
	p := party{conf: conf}
	for _, share := range shares {
		signer, err := conf.Signer(share)
		if err != nil {
			panic(err)
		}
		p.signers = append(p.signers, signer)
	}
	return p
}

// check makes one full signature and verifies it, then asks the signer to
// sign 16 times at once with the same commitment: exactly one may succeed.
func check(p party, outer sync.Locker) error {
	message := []byte("check")
	list := frost.CommitmentList{p.signers[0].Commit(), p.signers[1].Commit()}
	list.Sort()
	var shares []*frost.SignatureShare
	for _, signer := range p.signers {
		share, err := signer.Sign(message, list)
		if err != nil {
			return err
		}
		shares = append(shares, share)
	}
	if _, err := p.conf.AggregateSignatures(message, shares, list, true); err != nil {
		return err
	}

	reused := frost.CommitmentList{p.signers[0].Commit(), p.signers[1].Commit()}
	reused.Sort()
	var succeeded atomic.Int32
	var group sync.WaitGroup
	start := make(chan struct{})
	for range 16 {
		group.Add(1)
		go func() {
			defer group.Done()
			mine := append(frost.CommitmentList(nil), reused...)
			<-start
			outer.Lock()
			_, err := p.signers[0].Sign(message, mine)
			outer.Unlock()
			if err == nil {
				succeeded.Add(1)
			}
		}()
	}
	close(start)
	group.Wait()
	if n := succeeded.Load(); n != 1 {
		return fmt.Errorf("%d of 16 concurrent Sign calls with one commitment succeeded, want 1", n)
	}
	return nil
}

func run(mode, lockKind string, threads int, duration time.Duration) (opsPerSecond, cpus float64) {
	var outer sync.Locker = noLock{}
	if mode == "coarse" {
		outer = newLock(lockKind)
		frost.NewNonceLock = func() sync.Locker { return new(sync.Mutex) }
	} else {
		frost.NewNonceLock = func() sync.Locker { return newLock(lockKind) }
	}
	p := deal()
	if err := check(p, outer); err != nil {
		panic(fmt.Sprintf("%s/%s: %v", mode, lockKind, err))
	}

	runtime.GOMAXPROCS(threads)
	message := []byte("0123456789abcdef0123456789abcdef")
	signer := p.signers[0]
	var stop atomic.Bool
	counts := make([]int64, threads*8) // one counter per worker, a cache line apart
	var group sync.WaitGroup
	ready := make(chan struct{})
	for w := range threads {
		peer := p.signers[1].Commit()
		group.Add(1)
		go func() {
			defer group.Done()
			<-ready
			for !stop.Load() {
				outer.Lock()
				own := signer.Commit()
				outer.Unlock()
				list := frost.CommitmentList{own, peer}
				outer.Lock()
				_, err := signer.Sign(message, list)
				outer.Unlock()
				if err != nil {
					panic(err)
				}
				counts[w*8]++
			}
		}()
	}
	cpuBefore, started := cpuSeconds(), time.Now()
	close(ready)
	time.Sleep(duration)
	stop.Store(true)
	group.Wait()
	elapsed := time.Since(started).Seconds()
	var total int64
	for w := range threads {
		total += counts[w*8]
	}
	return float64(total) / elapsed, (cpuSeconds() - cpuBefore) / elapsed
}

func main() {
	modes := flag.String("modes", "coarse,fine", "comma separated: coarse, fine")
	locks := flag.String("locks", "mutex,tas,ttas,backoff", "comma separated lock kinds")
	threadList := flag.String("threads", "1,2,4,6", "comma separated thread counts")
	seconds := flag.Float64("seconds", 3, "seconds per cell")
	repeats := flag.Int("repeats", 1, "runs per cell")
	flag.Parse()

	fmt.Println("mode,lock,threads,run,signatures_per_s,cpus_used")
	for _, mode := range strings.Split(*modes, ",") {
		for _, lock := range strings.Split(*locks, ",") {
			for _, field := range strings.Split(*threadList, ",") {
				threads, err := strconv.Atoi(field)
				if err != nil {
					fmt.Fprintln(os.Stderr, err)
					os.Exit(2)
				}
				for r := 1; r <= *repeats; r++ {
					rate, cpus := run(mode, lock, threads, time.Duration(*seconds*float64(time.Second)))
					fmt.Printf("%s,%s,%d,%d,%.0f,%.2f\n", mode, lock, threads, r, rate, cpus)
				}
			}
		}
	}
}
