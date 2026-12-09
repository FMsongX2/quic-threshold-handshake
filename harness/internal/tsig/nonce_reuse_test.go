package tsig

import (
	"encoding/binary"
	"testing"
)

// A FROST nonce must sign once. A second signature share made with the same
// nonce and a different message reveals the key share. This test checks that
// a signer refuses a second sign request that names the same commitment, for
// the same message and for another one, and that a fresh commitment still
// works. It holds for the frost library, which erases the nonce after it made
// a share, and for the fast implementation, which marks the commitment used.
func TestFrostRefusesSecondSignWithSameCommitment(t *testing.T) {
	for _, impl := range []string{FrostImplLibrary, FrostImplFast} {
		_, shares := deal(t, SchemeFrost, 2, 3)
		signers := make([]*Signer, 2)
		commitments := make([][]byte, 2)
		commit := func(i int) []byte {
			out, err := signers[i].handle(OpFrostCommit, binary.BigEndian.AppendUint16(nil, 1))
			if err != nil {
				t.Fatalf("%s: signer %d commit: %v", impl, i+1, err)
			}
			return out
		}
		for i := range signers {
			s, err := NewSigner(shares[i])
			if err != nil {
				t.Fatal(err)
			}
			if err := s.SetFrostImpl(impl); err != nil {
				t.Fatal(err)
			}
			signers[i] = s
			commitments[i] = commit(i)
		}

		list := rawList{commitments[0], commitments[1]}
		first := encodeFrostSign([]byte("message one"), []rawList{list})
		if _, err := signers[0].handle(OpFrostSign, first); err != nil {
			t.Fatalf("%s: first sign request: %v", impl, err)
		}
		if _, err := signers[0].handle(OpFrostSign, first); err == nil {
			t.Fatalf("%s: signer accepted a second sign request with the same commitment and message", impl)
		}
		other := encodeFrostSign([]byte("message two"), []rawList{list})
		if _, err := signers[0].handle(OpFrostSign, other); err == nil {
			t.Fatalf("%s: signer accepted a sign request for another message with the same commitment", impl)
		}

		// A new commitment of the same signer still works, so the refusal is
		// about the used nonce and not about the signer.
		fresh := rawList{commit(0), commitments[1]}
		again := encodeFrostSign([]byte("message two"), []rawList{fresh})
		if _, err := signers[0].handle(OpFrostSign, again); err != nil {
			t.Fatalf("%s: sign request with a fresh commitment: %v", impl, err)
		}
	}
}
