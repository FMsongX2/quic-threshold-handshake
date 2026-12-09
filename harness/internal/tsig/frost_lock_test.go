package tsig

import (
	"crypto"
	"crypto/ed25519"
	"errors"
	"net"
	"testing"
)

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
		pub, shares := deal(t, SchemeFrost, 2, 3)
		var addrs []string
		for _, share := range shares {
			signer, err := NewSigner(share)
			if err != nil {
				t.Fatal(err)
			}
			if err := signer.SetFrostLock(FrostLockFine); err != nil {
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
		coordinator, err := NewCoordinator(pub, addrs, opts)
		if err != nil {
			t.Fatal(err)
		}
		public := coordinator.Public().(ed25519.PublicKey)
		const parallel = 200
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
				t.Errorf("%+v: %v", opts, err)
			}
		}
	}
}

func TestUnknownFrostLockScopeIsRefused(t *testing.T) {
	pub, addrs := startSigners(t, SchemeFrost, 2, 3)
	if _, err := NewCoordinator(pub, addrs, Options{FrostLock: "none"}); err == nil {
		t.Error("coordinator accepted an unknown frost lock scope")
	}
}
