package tsig

import (
	"bytes"
	"cmp"
	"encoding/binary"
	"errors"
	"slices"
	"time"

	"github.com/bytemare/ecc"
	"github.com/bytemare/frost"

	"github.com/FMsongX2/quic-threshold-handshake/harness/fastfrost"
)

// Sizes of the frost library's encodings for Ed25519.
const (
	// A commitment is the group, the commitment number, the signer and the
	// hiding and binding points.
	frostCommitmentSize = 1 + 8 + 2 + 32 + 32
	// A signature share is the ciphersuite, the signer and a scalar.
	frostShareSize = 1 + 2 + 32
	// A list starts with the group and the number of commitments.
	frostListHeader = 1 + 2
)

// FROST implementations of a signer.
const (
	// FrostImplLibrary signs with the frost library.
	FrostImplLibrary = "library"
	// FrostImplFast signs with the fastfrost package, which takes no lock
	// and answers OpFrostSignEcho.
	FrostImplFast = "fast"
)

// rawList is a commitment list as the encoded commitments of its signers. The
// coordinator hands commitments from the signers that made them to the
// signers that sign, and does not decode the points on the way.
type rawList [][]byte

func commitmentSigner(commitment []byte) uint16 {
	return binary.LittleEndian.Uint16(commitment[9:11])
}

func (l rawList) sort() {
	slices.SortFunc(l, func(a, b []byte) int { return cmp.Compare(commitmentSigner(a), commitmentSigner(b)) })
}

// encode returns the list in the encoding of frost.CommitmentList.
func (l rawList) encode() []byte {
	out := make([]byte, frostListHeader, frostListHeader+len(l)*frostCommitmentSize)
	out[0] = l[0][0]
	binary.LittleEndian.PutUint16(out[1:], uint16(len(l)))
	for _, commitment := range l {
		out = append(out, commitment...)
	}
	return out
}

// frostShare is one signer's answer for one session.
type frostShare struct {
	// encoded is the share in the encoding of frost.SignatureShare.
	encoded []byte
	// groupCommitment is the group commitment the signer reported, with
	// OpFrostSignEcho.
	groupCommitment []byte
}

// decodeShares splits a sign response into its count signature shares.
func decodeShares(payload []byte, count int, echo bool) ([]frostShare, error) {
	size := frostShareSize
	if echo {
		size += 32
	}
	if len(payload) != count*size {
		return nil, errors.New("tsig: malformed signature share batch")
	}
	shares := make([]frostShare, count)
	for i := range shares {
		answer := payload[i*size : (i+1)*size]
		shares[i].encoded = answer[:frostShareSize]
		if echo {
			shares[i].groupCommitment = answer[frostShareSize:]
		}
	}
	return shares, nil
}

// aggregateEchoed builds the signature from the group commitment the signers
// reported. It reports false when they reported none or do not agree.
func aggregateEchoed(shares []frostShare) ([]byte, bool) {
	if len(shares) == 0 || shares[0].groupCommitment == nil {
		return nil, false
	}
	var commitment [32]byte
	copy(commitment[:], shares[0].groupCommitment)
	scalars := make([][32]byte, len(shares))
	for i, share := range shares {
		if !bytes.Equal(share.groupCommitment, commitment[:]) {
			return nil, false
		}
		copy(scalars[i][:], share.encoded[3:])
	}
	signature, err := fastfrost.Aggregate(commitment, scalars)
	if err != nil {
		return nil, false
	}
	return signature[:], true
}

// SetFrostImpl chooses the FROST implementation of a signer, FrostImplLibrary
// unless set. Call it before serving.
func (s *Signer) SetFrostImpl(impl string) error {
	switch impl {
	case "", FrostImplLibrary:
		return nil
	case FrostImplFast:
	default:
		return errors.New("tsig: unknown frost implementation " + impl)
	}
	if s.newFast == nil {
		return errors.New("tsig: the fast frost implementation needs a FROST share")
	}
	fast, err := s.newFast()
	if err != nil {
		return err
	}
	s.handle = s.fastHandler(fast)
	return nil
}

// fastHandler answers the FROST operations with fastfrost, in the encodings
// of the frost library.
func (s *Signer) fastHandler(fast *fastfrost.Signer) func(Op, []byte) ([]byte, error) {
	group, suite := byte(ecc.Edwards25519Sha512), byte(frost.Ed25519)
	return func(op Op, payload []byte) ([]byte, error) {
		started := time.Now()
		switch op {
		case OpFrostCommit:
			if len(payload) != 2 {
				return nil, errors.New("tsig: malformed commit request")
			}
			count := int(binary.BigEndian.Uint16(payload))
			if count == 0 || count > maxCommitBatch {
				return nil, errors.New("tsig: commit batch size out of range")
			}
			out := make([]byte, 0, count*frostCommitmentSize)
			for range count {
				c := fast.Commit()
				out = append(out, group)
				out = binary.LittleEndian.AppendUint64(out, c.ID)
				out = binary.LittleEndian.AppendUint16(out, c.Signer)
				out = append(out, c.Hiding[:]...)
				out = append(out, c.Binding[:]...)
			}
			s.record(&s.commits, count, started, started)
			return out, nil
		case OpFrostSign, OpFrostSignEcho:
			message, lists, err := splitFrostSign(payload)
			if err != nil {
				return nil, err
			}
			out := make([]byte, 0, len(lists)*(frostShareSize+32))
			var list [fastfrost.MaxSigners]fastfrost.Commitment
			for _, encoded := range lists {
				if len(encoded) < frostListHeader || encoded[0] != group {
					return nil, errors.New("tsig: malformed commitment list")
				}
				n := int(binary.LittleEndian.Uint16(encoded[1:]))
				if n > len(list) || len(encoded) != frostListHeader+n*frostCommitmentSize {
					return nil, errors.New("tsig: malformed commitment list")
				}
				for i := range n {
					c := encoded[frostListHeader+i*frostCommitmentSize:]
					list[i].ID = binary.LittleEndian.Uint64(c[1:])
					list[i].Signer = binary.LittleEndian.Uint16(c[9:])
					copy(list[i].Hiding[:], c[11:43])
					copy(list[i].Binding[:], c[43:75])
				}
				share, commitment, err := fast.Sign(message, list[:n])
				if err != nil {
					return nil, err
				}
				out = append(out, suite, 0, 0)
				binary.LittleEndian.PutUint16(out[len(out)-2:], fast.ID())
				out = append(out, share[:]...)
				if op == OpFrostSignEcho {
					out = append(out, commitment[:]...)
				}
			}
			s.record(&s.signs, len(lists), started, started)
			return out, nil
		}
		return nil, errUnsupportedOp(op)
	}
}
