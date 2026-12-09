package tsig

import (
	"crypto"
	"crypto/ed25519"
	"errors"
	"net"
	"testing"
)

// startFrostSigners deals a FROST key and serves one signer per share over
// TCP. impls gives the implementation of each signer in turn and is repeated
// when it is shorter than the signers.
func startFrostSigners(t *testing.T, threshold, signers int, lock string, impls ...string) (*Public, []string) {
	t.Helper()
	pub, shares := deal(t, SchemeFrost, threshold, signers)
	var addrs []string
	for i, share := range shares {
		signer, err := NewSigner(share)
		if err != nil {
			t.Fatal(err)
		}
		if err := signer.SetFrostLock(lock); err != nil {
			t.Fatal(err)
		}
		if err := signer.SetFrostImpl(impls[i%len(impls)]); err != nil {
			t.Fatal(err)
		}
		ln, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { ln.Close() })
		go signer.Serve(ln)
		addrs = append(addrs, ln.Addr().String())
	}
	return pub, addrs
}

// signConcurrently makes parallel signatures at the same time and verifies
// each with the standard library.
func signConcurrently(t *testing.T, coordinator *Coordinator, parallel int) {
	t.Helper()
	public := coordinator.Public().(ed25519.PublicKey)
	errs := make(chan error, parallel)
	for i := range parallel {
		go func() {
			message := []byte{byte(i), byte(i >> 8), 'm'}
			signature, err := coordinator.Sign(nil, message, crypto.Hash(0))
			if err == nil && !ed25519.Verify(public, message, signature) {
				err = errors.New("Ed25519 signature rejected")
			}
			errs <- err
		}()
	}
	for range parallel {
		if err := <-errs; err != nil {
			t.Error(err)
		}
	}
}

// With the fine scope nothing serializes the frost library: signers compute
// overlapping requests on several threads and the coordinator aggregates
// overlapping signatures. A share computed from another request's state
// yields a signature the standard library rejects.
func TestFrostFineLockSignsConcurrently(t *testing.T) {
	for _, opts := range []Options{
		{FrostLock: FrostLockFine, Conns: 4},
		{FrostLock: FrostLockFine, Conns: 4, Precompute: true},
		{FrostLock: FrostLockFine, Conns: 4, Policy: PolicyHedge, Precompute: true},
	} {
		pub, addrs := startFrostSigners(t, 2, 3, FrostLockFine, FrostImplLibrary)
		coordinator, err := NewCoordinator(pub, addrs, opts)
		if err != nil {
			t.Fatal(err)
		}
		signConcurrently(t, coordinator, 200)
	}
}

// The fast implementation takes no lock at all, and with FrostEcho the
// coordinator builds the signature from the group commitment the signers
// report. Signers of the two implementations must also work in one session,
// where the coordinator computes the group commitment itself.
func TestFrostFastSignsConcurrently(t *testing.T) {
	cases := []struct {
		impls []string
		opts  Options
	}{
		{[]string{FrostImplFast}, Options{FrostEcho: true, Conns: 4}},
		{[]string{FrostImplFast}, Options{FrostEcho: true, Conns: 4, Precompute: true}},
		{[]string{FrostImplFast}, Options{FrostEcho: true, Conns: 4, Policy: PolicyHedge, Precompute: true}},
		{[]string{FrostImplFast}, Options{FrostLock: FrostLockFine, Conns: 4, Precompute: true}},
		{[]string{FrostImplFast, FrostImplLibrary}, Options{FrostLock: FrostLockFine, Conns: 4, Precompute: true}},
	}
	for _, tc := range cases {
		pub, addrs := startFrostSigners(t, 2, 3, FrostLockFine, tc.impls...)
		coordinator, err := NewCoordinator(pub, addrs, tc.opts)
		if err != nil {
			t.Fatal(err)
		}
		signConcurrently(t, coordinator, 200)
	}
}

// A signer that runs the frost library does not report the group commitment.
func TestFrostEchoNeedsFastSigners(t *testing.T) {
	pub, addrs := startFrostSigners(t, 2, 3, FrostLockCoarse, FrostImplLibrary)
	coordinator, err := NewCoordinator(pub, addrs, Options{FrostEcho: true})
	if err != nil {
		t.Fatal(err)
	}
	if _, err := coordinator.Sign(nil, []byte("m"), crypto.Hash(0)); err == nil {
		t.Error("coordinator signed with FrostEcho against signers that cannot report the group commitment")
	}
}

func TestUnknownFrostLockScopeIsRefused(t *testing.T) {
	pub, addrs := startSigners(t, SchemeFrost, 2, 3)
	if _, err := NewCoordinator(pub, addrs, Options{FrostLock: "none"}); err == nil {
		t.Error("coordinator accepted an unknown frost lock scope")
	}
}
