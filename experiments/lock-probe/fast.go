package main

import (
	"crypto/ed25519"
	"fmt"
	"sync"
	"sync/atomic"
	"time"

	"github.com/bytemare/frost"
	"github.com/bytemare/frost/debug"

	"github.com/FMsongX2/quic-threshold-handshake/harness/fastfrost"
)

func dealFast(threshold, signers int, opts fastfrost.Options) ([]*fastfrost.Signer, ed25519.PublicKey) {
	shares, verificationKey, _ := debug.TrustedDealerKeygen(frost.Ed25519, nil, uint16(threshold), uint16(signers))
	out := make([]*fastfrost.Signer, len(shares))
	for i, share := range shares {
		signer, err := fastfrost.NewSigner(share.Identifier(), threshold, signers, share.SecretKey().Encode(),
			verificationKey.Encode(), opts)
		if err != nil {
			panic(err)
		}
		out[i] = signer
	}
	return out, verificationKey.Encode()
}

// checkFast makes one full signature and verifies it with the standard
// library, then asks a signer to sign 16 times at once with one commitment:
// exactly one may succeed.
func checkFast(signers []*fastfrost.Signer, public ed25519.PublicKey) error {
	message := []byte("check")
	list := make([]fastfrost.Commitment, len(signers))
	for i, signer := range signers {
		list[i] = signer.Commit()
	}
	shares := make([][32]byte, len(signers))
	var commitment [32]byte
	for i, signer := range signers {
		var err error
		if shares[i], commitment, err = signer.Sign(message, list); err != nil {
			return err
		}
	}
	signature, err := fastfrost.Aggregate(commitment, shares)
	if err != nil {
		return err
	}
	if !ed25519.Verify(public, message, signature[:]) {
		return fmt.Errorf("signature does not verify")
	}

	for i, signer := range signers {
		list[i] = signer.Commit()
	}
	var succeeded atomic.Int32
	var group sync.WaitGroup
	start := make(chan struct{})
	for range 16 {
		group.Add(1)
		go func() {
			defer group.Done()
			<-start
			if _, _, err := signers[0].Sign(message, list); err == nil {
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

// runFast measures signatures per second of one fastfrost signer, with the
// same unit of work as runSigner: one Commit and one Sign of a FROST (2, 2)
// signer. Unlike runSigner it decodes the other signer's commitment from its
// encoding in every Sign, as a signer that receives a request does.
//
//	fast         the slot array, no lock
//	fast-locked  the same signer with its per-commitment state in a map
//	             behind a mutex
func runFast(mode string, threads int, duration time.Duration) result {
	signers, public := dealFast(2, 2, fastfrost.Options{Locked: mode == "fast-locked"})
	if err := checkFast(signers, public); err != nil {
		panic(fmt.Sprintf("%s: %v", mode, err))
	}
	message := []byte("0123456789abcdef0123456789abcdef")
	return measure(threads, duration, func(int) func() {
		list := []fastfrost.Commitment{{}, signers[1].Commit()}
		return func() {
			list[0] = signers[0].Commit()
			if _, _, err := signers[0].Sign(message, list); err != nil {
				panic(err)
			}
		}
	})
}

// runEcho measures what a coordinator computes when the signers report the
// group commitment: the sum of the shares.
func runEcho(quorum, threads int, duration time.Duration) result {
	signers, public := dealFast(quorum, quorum, fastfrost.Options{})
	if err := checkFast(signers, public); err != nil {
		panic(err)
	}
	message := []byte("0123456789abcdef0123456789abcdef")
	list := make([]fastfrost.Commitment, quorum)
	for i, signer := range signers {
		list[i] = signer.Commit()
	}
	shares := make([][32]byte, quorum)
	var commitment [32]byte
	for i, signer := range signers {
		var err error
		if shares[i], commitment, err = signer.Sign(message, list); err != nil {
			panic(err)
		}
	}
	return measure(threads, duration, func(int) func() {
		return func() {
			if _, err := fastfrost.Aggregate(commitment, shares); err != nil {
				panic(err)
			}
		}
	})
}
