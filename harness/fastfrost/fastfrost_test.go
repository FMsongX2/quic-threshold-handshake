package fastfrost_test

import (
	"crypto/ed25519"
	"encoding/binary"
	"errors"
	"sync"
	"sync/atomic"
	"testing"

	"github.com/bytemare/ecc"
	"github.com/bytemare/frost"
	"github.com/bytemare/frost/debug"

	"github.com/FMsongX2/quic-threshold-handshake/harness/fastfrost"
)

type group struct {
	conf    *frost.Configuration
	library []*frost.Signer
	fast    []*fastfrost.Signer
	public  ed25519.PublicKey
}

func deal(t testing.TB, threshold, signers int, opts fastfrost.Options) group {
	t.Helper()
	shares, verificationKey, _ := debug.TrustedDealerKeygen(frost.Ed25519, nil, uint16(threshold), uint16(signers))
	conf := &frost.Configuration{
		Ciphersuite: frost.Ed25519, Threshold: uint16(threshold), MaxSigners: uint16(signers),
		VerificationKey: verificationKey,
	}
	for _, share := range shares {
		conf.SignerPublicKeyShares = append(conf.SignerPublicKeyShares, share.PublicKeyShare())
	}
	if err := conf.Init(); err != nil {
		t.Fatal(err)
	}
	g := group{conf: conf, public: verificationKey.Encode()}
	for _, share := range shares {
		library, err := conf.Signer(share)
		if err != nil {
			t.Fatal(err)
		}
		fast, err := fastfrost.NewSigner(share.Identifier(), threshold, signers, share.SecretKey().Encode(),
			verificationKey.Encode(), opts)
		if err != nil {
			t.Fatal(err)
		}
		g.library = append(g.library, library)
		g.fast = append(g.fast, fast)
	}
	return g
}

// toLibrary and fromLibrary convert a commitment through the library's wire
// encoding: group, commitment number, signer, hiding and binding points.
func toLibrary(t *testing.T, c fastfrost.Commitment) *frost.Commitment {
	t.Helper()
	encoded := []byte{byte(ecc.Edwards25519Sha512)}
	encoded = binary.LittleEndian.AppendUint64(encoded, c.ID)
	encoded = binary.LittleEndian.AppendUint16(encoded, c.Signer)
	encoded = append(encoded, c.Hiding[:]...)
	encoded = append(encoded, c.Binding[:]...)
	out := new(frost.Commitment)
	if err := out.Decode(encoded); err != nil {
		t.Fatal(err)
	}
	return out
}

func fromLibrary(c *frost.Commitment) fastfrost.Commitment {
	encoded := c.Encode()
	out := fastfrost.Commitment{ID: c.CommitmentID, Signer: c.SignerID}
	copy(out.Hiding[:], encoded[11:43])
	copy(out.Binding[:], encoded[43:75])
	return out
}

func libraryShare(t *testing.T, signer uint16, share [32]byte) *frost.SignatureShare {
	t.Helper()
	encoded := []byte{byte(frost.Ed25519)}
	encoded = binary.LittleEndian.AppendUint16(encoded, signer)
	encoded = append(encoded, share[:]...)
	out := new(frost.SignatureShare)
	if err := out.Decode(encoded); err != nil {
		t.Fatal(err)
	}
	return out
}

// Every share this package makes must be the share RFC 9591 defines: the
// library checks each one against the signer's public key share, also when
// the other signers of the session are the library's own.
func TestSharesVerifyAgainstLibrary(t *testing.T) {
	cases := []struct {
		threshold, signers int
		chosen             []int  // signers of the session, by index
		fast               []bool // which of them this package signs for
	}{
		{2, 2, []int{0, 1}, []bool{true, true}},
		{2, 3, []int{0, 2}, []bool{true, false}},
		{2, 3, []int{1, 2}, []bool{false, true}},
		{3, 5, []int{0, 2, 4}, []bool{true, true, true}},
		{3, 5, []int{1, 2, 3}, []bool{false, true, false}},
		{3, 5, []int{0, 1, 2, 3, 4}, []bool{true, false, true, false, true}},
	}
	message := []byte("TLS 1.3, server CertificateVerify")
	for _, tc := range cases {
		g := deal(t, tc.threshold, tc.signers, fastfrost.Options{})
		var list []fastfrost.Commitment
		var libraryList frost.CommitmentList
		for k, i := range tc.chosen {
			if tc.fast[k] {
				c := g.fast[i].Commit()
				list = append(list, c)
				libraryList = append(libraryList, toLibrary(t, c))
			} else {
				c := g.library[i].Commit()
				list = append(list, fromLibrary(c))
				libraryList = append(libraryList, c)
			}
		}
		var shares []*frost.SignatureShare
		var fastShares [][32]byte
		var commitment [32]byte
		for k, i := range tc.chosen {
			if !tc.fast[k] {
				share, err := g.library[i].Sign(message, libraryList)
				if err != nil {
					t.Fatal(err)
				}
				shares = append(shares, share)
				continue
			}
			share, reported, err := g.fast[i].Sign(message, list)
			if err != nil {
				t.Fatal(err)
			}
			converted := libraryShare(t, uint16(i+1), share)
			if err := g.conf.VerifySignatureShare(converted, message, libraryList); err != nil {
				t.Errorf("%+v: share of signer %d: %v", tc, i+1, err)
			}
			shares = append(shares, converted)
			fastShares = append(fastShares, share)
			commitment = reported
		}
		signature, err := g.conf.AggregateSignatures(message, shares, libraryList, true)
		if err != nil {
			t.Fatalf("%+v: %v", tc, err)
		}
		encoded := append(signature.R.Encode(), signature.Z.Encode()...)
		if !ed25519.Verify(g.public, message, encoded) {
			t.Errorf("%+v: Ed25519 signature rejected", tc)
		}
		if string(commitment[:]) != string(signature.R.Encode()) {
			t.Errorf("%+v: reported group commitment differs from the library's", tc)
		}
		if len(fastShares) == len(tc.chosen) {
			own, err := fastfrost.Aggregate(commitment, fastShares)
			if err != nil || string(own[:]) != string(encoded) {
				t.Errorf("%+v: Aggregate differs from the library's signature (%v)", tc, err)
			}
		}
	}
}

func session(g group, chosen ...int) []fastfrost.Commitment {
	var list []fastfrost.Commitment
	for _, i := range chosen {
		list = append(list, g.fast[i].Commit())
	}
	return list
}

// Two shares made with one nonce reveal the key share, so of the calls that
// present one commitment at the same time exactly one may sign.
func TestOneSignPerCommitment(t *testing.T) {
	for _, opts := range []fastfrost.Options{{}, {Locked: true}} {
		g := deal(t, 2, 3, opts)
		for range 50 {
			list := session(g, 0, 1)
			var signed, refused atomic.Int32
			var wait sync.WaitGroup
			start := make(chan struct{})
			for w := range 16 {
				wait.Add(1)
				go func() {
					defer wait.Done()
					<-start
					_, _, err := g.fast[0].Sign([]byte{byte(w)}, list)
					switch {
					case err == nil:
						signed.Add(1)
					case errors.Is(err, fastfrost.ErrUsed), errors.Is(err, fastfrost.ErrUnknown):
						refused.Add(1)
					default:
						t.Error(err)
					}
				}()
			}
			close(start)
			wait.Wait()
			if signed.Load() != 1 || refused.Load() != 15 {
				t.Fatalf("%+v: %d calls signed and %d were refused, want 1 and 15", opts, signed.Load(), refused.Load())
			}
		}
	}
}

// A list that carries another commitment under this signer's number must be
// refused without using the nonce up: otherwise anyone who can guess a number
// could invalidate a commitment it never saw.
func TestWrongListKeepsCommitment(t *testing.T) {
	for _, opts := range []fastfrost.Options{{}, {Locked: true}} {
		g := deal(t, 2, 3, opts)
		list := session(g, 0, 1)
		forged := append([]fastfrost.Commitment(nil), list...)
		forged[0].Binding = list[1].Binding
		if _, _, err := g.fast[0].Sign([]byte("m"), forged); !errors.Is(err, fastfrost.ErrMismatch) {
			t.Fatalf("%+v: forged list: %v, want ErrMismatch", opts, err)
		}
		malformed := append([]fastfrost.Commitment(nil), list...)
		malformed[1].Hiding = [32]byte{2} // not a point
		if _, _, err := g.fast[0].Sign([]byte("m"), malformed); !errors.Is(err, fastfrost.ErrPoint) {
			t.Fatalf("%+v: malformed list: %v, want ErrPoint", opts, err)
		}
		if _, _, err := g.fast[0].Sign([]byte("m"), list); err != nil {
			t.Fatalf("%+v: the commitment was used up: %v", opts, err)
		}
		if _, _, err := g.fast[0].Sign([]byte("m"), list); err == nil {
			t.Fatalf("%+v: second Sign with one commitment succeeded", opts)
		}
	}
}

func TestCommitmentExpiresAfterWindow(t *testing.T) {
	g := deal(t, 2, 2, fastfrost.Options{Window: 8})
	old := session(g, 0, 1)
	for range 7 {
		g.fast[0].Commit()
	}
	if _, _, err := g.fast[0].Sign([]byte("m"), old); err != nil {
		t.Fatalf("commitment inside the window: %v", err)
	}
	old = session(g, 0, 1)
	for range 8 {
		g.fast[0].Commit()
	}
	if _, _, err := g.fast[0].Sign([]byte("m"), old); !errors.Is(err, fastfrost.ErrUnknown) {
		t.Fatalf("commitment outside the window: %v, want ErrUnknown", err)
	}
}

func TestListIsValidated(t *testing.T) {
	g := deal(t, 2, 3, fastfrost.Options{})
	list := session(g, 0, 1, 2)
	for name, bad := range map[string][]fastfrost.Commitment{
		"too short":  list[:1],
		"unsorted":   {list[1], list[0]},
		"duplicate":  {list[0], list[0]},
		"not listed": list[1:],
	} {
		if _, _, err := g.fast[0].Sign([]byte("m"), bad); err == nil {
			t.Errorf("%s list accepted", name)
		}
	}
}

func TestCallsDoNotAllocate(t *testing.T) {
	g := deal(t, 3, 5, fastfrost.Options{})
	message := make([]byte, 130)
	peers := []fastfrost.Commitment{{}, g.fast[1].Commit(), g.fast[2].Commit()}
	g.fast[0].Sign(message, session(g, 0, 1, 2)) // computes the interpolation coefficient once
	allocations := testing.AllocsPerRun(200, func() {
		peers[0] = g.fast[0].Commit()
		if _, _, err := g.fast[0].Sign(message, peers); err != nil {
			t.Fatal(err)
		}
	})
	if allocations != 0 {
		t.Errorf("Commit and Sign allocated %.1f times per call", allocations)
	}
}
