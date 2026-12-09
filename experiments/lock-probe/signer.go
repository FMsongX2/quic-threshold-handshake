package main

import (
	"fmt"
	"sync"
	"sync/atomic"
	"time"

	"github.com/bytemare/frost"
	"github.com/bytemare/frost/debug"
)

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

// runSigner measures signatures per second of one signer.
//
//	coarse    one lock of the given kind around every library call, as in
//	          the signer service
//	fine      no outer lock; the library guards its nonce table with a lock
//	          of the given kind
//	fine-cow  fine, and the library reads its lambda registry from a
//	          snapshot instead of taking a read lock
func runSigner(mode, lockKind string, threads int, duration time.Duration) result {
	var outer sync.Locker = noLock{}
	switch mode {
	case "coarse":
		outer = newLock(lockKind)
	case "fine", "fine-cow":
		frost.NewNonceLock = func() sync.Locker { return newLock(lockKind) }
		frost.LambdaCopyOnWrite = mode == "fine-cow"
	default:
		panic("unknown mode " + mode)
	}
	p := deal()
	if err := check(p, outer); err != nil {
		panic(fmt.Sprintf("%s/%s: %v", mode, lockKind, err))
	}

	message := []byte("0123456789abcdef0123456789abcdef")
	signer := p.signers[0]
	return measure(threads, duration, func(int) func() {
		peer := p.signers[1].Commit()
		return func() {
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
		}
	})
}
