// Package fastfrost is a FROST(Ed25519, SHA-512) signer (RFC 9591) built so
// that threads calling one signer share as little as possible.
//
// It differs from a direct implementation of the RFC in where state lives and
// in how the group commitment is computed; the signature shares it produces
// are the ones the RFC defines.
//
//   - Nonces are not stored. A commitment has a number, and the two nonces
//     are derived from a secret seed, the key share and that number, once to
//     make the commitment and once more to sign.
//   - What is stored per commitment is one word that says whether the number
//     was used and a tag of the commitment. Sign claims the number with a
//     single compare-and-swap, so of the calls that present one commitment
//     exactly one signs. No lock is taken.
//   - Commitment numbers are handed out in blocks, one block per thread at a
//     time, so that making a commitment does not write a counter every
//     thread shares.
//   - A call allocates nothing on the heap.
//   - The signer's own part of the group commitment is one fixed-base
//     multiplication by a secret scalar, in constant time. The parts of the
//     other signers depend on public values only and use a variable-time
//     multiplication.
//
// Sign also returns the group commitment, which is the R of the final
// signature, so that a coordinator need not compute it again.
//
// The code has not been reviewed for security.
package fastfrost

import (
	"crypto/rand"
	"crypto/sha512"
	"encoding/binary"
	"errors"
	"maps"
	"sync"
	"sync/atomic"

	"filippo.io/edwards25519"
)

const (
	contextString = "FROST-ED25519-SHA512-v1"
	// MaxSigners bounds the signers of a key so that a call can keep its
	// working values on the stack.
	MaxSigners = 16
	// DefaultWindow is the number of most recent commitments that stay
	// valid when Options.Window is zero.
	DefaultWindow = 1 << 20
	// idBlockSize is the number of commitment numbers a thread takes from
	// the shared counter at once. Windows too small for blocks use the
	// counter for every commitment.
	idBlockSize    = 64
	minBlockWindow = 1 << 12
)

// Errors returned by Sign.
var (
	ErrList       = errors.New("fastfrost: commitment list is not a sorted list of t to n distinct signers")
	ErrNotInList  = errors.New("fastfrost: signer is not in the commitment list")
	ErrPoint      = errors.New("fastfrost: invalid nonce commitment")
	ErrUnknown    = errors.New("fastfrost: unknown or expired commitment")
	ErrUsed       = errors.New("fastfrost: commitment was already used")
	ErrMismatch   = errors.New("fastfrost: commitment in the list is not the one this signer made")
	ErrParameters = errors.New("fastfrost: invalid signer parameters")
)

var (
	identity   = edwards25519.NewIdentityPoint()
	zeroScalar = edwards25519.NewScalar()
)

// Commitment is one signer's nonce commitment as it appears in a commitment
// list.
type Commitment struct {
	// ID is the number the signer gave the commitment.
	ID      uint64
	Signer  uint16
	Hiding  [32]byte
	Binding [32]byte
}

// Options configures a Signer.
type Options struct {
	// Window is the number of most recent commitments that stay valid, a
	// power of two. Zero means DefaultWindow.
	Window int
	// Locked keeps the per-commitment state in a map behind a mutex instead
	// of the slot array. It exists to measure the difference.
	Locked bool
}

// slot holds the state of the commitment whose number maps to it.
type slot struct {
	// state is the commitment number shifted left by one, plus one once the
	// commitment was used.
	state atomic.Uint64
	tag   atomic.Uint64
}

// idBlock is a run of commitment numbers one thread hands out: next+1 to end.
type idBlock struct{ next, end uint64 }

// Signer holds one key share. Its methods may be called from any number of
// goroutines.
type Signer struct {
	id        uint16
	threshold int
	signers   int
	secret    edwards25519.Scalar
	secretKey [32]byte
	groupKey  [32]byte
	seed      [32]byte

	next  atomic.Uint64
	mask  uint64
	slots []slot
	// blocks caches one idBlock per thread; nil when numbers come straight
	// from next.
	blocks *sync.Pool

	locked   bool
	lockedMu sync.Mutex
	tags     map[uint64]uint64

	// lambdas maps the set of signers of a list, as a bit mask, to this
	// signer's interpolation coefficient. A reader loads the map and never
	// sees it change; a writer stores a new copy.
	lambdas  atomic.Pointer[map[uint64]edwards25519.Scalar]
	lambdaMu sync.Mutex
}

// NewSigner returns the signer with identifier id of a threshold-of-signers
// key. secret is the encoded key share and groupKey the encoded group public
// key.
func NewSigner(id uint16, threshold, signers int, secret, groupKey []byte, opts Options) (*Signer, error) {
	window := opts.Window
	if window == 0 {
		window = DefaultWindow
	}
	if id == 0 || int(id) > signers || threshold < 1 || threshold > signers || signers > MaxSigners ||
		window < 1 || window&(window-1) != 0 || len(groupKey) != 32 {
		return nil, ErrParameters
	}
	s := &Signer{id: id, threshold: threshold, signers: signers, mask: uint64(window - 1), locked: opts.Locked}
	if _, err := s.secret.SetCanonicalBytes(secret); err != nil {
		return nil, ErrParameters
	}
	copy(s.secretKey[:], secret)
	copy(s.groupKey[:], groupKey)
	if _, err := new(edwards25519.Point).SetBytes(groupKey); err != nil {
		return nil, ErrParameters
	}
	if _, err := rand.Read(s.seed[:]); err != nil {
		return nil, err
	}
	if s.locked {
		s.tags = make(map[uint64]uint64)
	} else {
		s.slots = make([]slot, window)
	}
	if window >= minBlockWindow {
		s.blocks = new(sync.Pool)
	}
	return s, nil
}

// ID returns the signer's identifier.
func (s *Signer) ID() uint16 { return s.id }

// nonce derives one of the two nonces of commitment id: H3 of the seed, the
// commitment number, which of the two it is, and the key share.
func (s *Signer) nonce(out *edwards25519.Scalar, id uint64, which byte) {
	var buf [len(contextString) + 5 + 32 + 8 + 1 + 32]byte
	b := append(buf[:0], contextString...)
	b = append(b, "nonce"...)
	b = append(b, s.seed[:]...)
	b = binary.LittleEndian.AppendUint64(b, id)
	b = append(b, which)
	b = append(b, s.secretKey[:]...)
	digest := sha512.Sum512(b)
	if _, err := out.SetUniformBytes(digest[:]); err != nil {
		panic(err)
	}
}

// newID returns a commitment number no other call gets. Numbers are within
// a quarter of the window of the newest one: a block that was left unused
// for longer is dropped, because an old number would take the slot of a
// commitment that is still valid.
func (s *Signer) newID() uint64 {
	if s.blocks == nil {
		return s.next.Add(1)
	}
	block, _ := s.blocks.Get().(*idBlock)
	if block == nil {
		block = new(idBlock)
	}
	if block.next == block.end || s.next.Load()-block.end >= (s.mask+1)/4 {
		block.end = s.next.Add(idBlockSize)
		block.next = block.end - idBlockSize
	}
	block.next++
	id := block.next
	s.blocks.Put(block)
	return id
}

func commitmentTag(c *Commitment) uint64 {
	var buf [64]byte
	copy(buf[:32], c.Hiding[:])
	copy(buf[32:], c.Binding[:])
	digest := sha512.Sum512(buf[:])
	return binary.LittleEndian.Uint64(digest[:8])
}

// Commit makes a nonce commitment. It stays valid until it is used or until
// the commitment numbers have advanced by about Window.
func (s *Signer) Commit() Commitment {
	id := s.newID()
	var hiding, binding edwards25519.Scalar
	s.nonce(&hiding, id, 0)
	s.nonce(&binding, id, 1)
	var point edwards25519.Point
	c := Commitment{ID: id, Signer: s.id}
	copy(c.Hiding[:], point.ScalarBaseMult(&hiding).Bytes())
	copy(c.Binding[:], point.ScalarBaseMult(&binding).Bytes())
	hiding.Set(zeroScalar)
	binding.Set(zeroScalar)

	tag := commitmentTag(&c)
	if s.locked {
		s.lockedMu.Lock()
		s.tags[id] = tag
		s.lockedMu.Unlock()
		return c
	}
	// The tag is stored first: a reader that sees the new state sees the new
	// tag. A reader that sees the old state with the new tag is refused.
	sl := &s.slots[id&s.mask]
	sl.tag.Store(tag)
	sl.state.Store(id << 1)
	return c
}

// take claims commitment id for one Sign call. Exactly one of the calls that
// present a commitment succeeds.
func (s *Signer) take(id, tag uint64) error {
	if s.locked {
		s.lockedMu.Lock()
		defer s.lockedMu.Unlock()
		stored, ok := s.tags[id]
		if !ok {
			return ErrUnknown
		}
		if stored != tag {
			return ErrMismatch
		}
		delete(s.tags, id)
		return nil
	}
	sl := &s.slots[id&s.mask]
	fresh := id << 1
	switch sl.state.Load() {
	case fresh:
	case fresh | 1:
		return ErrUsed
	default:
		return ErrUnknown
	}
	// A wrong list must not use up the commitment, so the tag is compared
	// before the claim. If the slot was given to a newer commitment in
	// between, the claim fails.
	if sl.tag.Load() != tag {
		return ErrMismatch
	}
	if !sl.state.CompareAndSwap(fresh, fresh|1) {
		return ErrUsed
	}
	return nil
}

func identifierScalar(out *[32]byte, id uint16) {
	*out = [32]byte{}
	binary.LittleEndian.PutUint16(out[:], id)
}

func smallScalar(v uint16) edwards25519.Scalar {
	var encoded [32]byte
	identifierScalar(&encoded, v)
	var s edwards25519.Scalar
	if _, err := s.SetCanonicalBytes(encoded[:]); err != nil {
		panic(err)
	}
	return s
}

// lambda returns this signer's Lagrange coefficient for the signers in mask.
func (s *Signer) lambda(mask uint64) edwards25519.Scalar {
	if known := s.lambdas.Load(); known != nil {
		if value, ok := (*known)[mask]; ok {
			return value
		}
	}
	own := smallScalar(s.id)
	numerator, denominator := smallScalar(1), smallScalar(1)
	for id := uint16(1); int(id) <= s.signers; id++ {
		if id == s.id || mask&(1<<(id-1)) == 0 {
			continue
		}
		other := smallScalar(id)
		numerator.Multiply(&numerator, &other)
		other.Subtract(&other, &own)
		denominator.Multiply(&denominator, &other)
	}
	var value edwards25519.Scalar
	value.Multiply(&numerator, denominator.Invert(&denominator))

	s.lambdaMu.Lock()
	defer s.lambdaMu.Unlock()
	updated := map[uint64]edwards25519.Scalar{mask: value}
	if known := s.lambdas.Load(); known != nil {
		maps.Copy(updated, *known)
	}
	s.lambdas.Store(&updated)
	return value
}

// hashToScalar sets out to SHA-512 of the parts, reduced.
func hashToScalar(out *edwards25519.Scalar, parts ...[]byte) {
	var stack [512]byte
	b := stack[:0]
	for _, part := range parts {
		b = append(b, part...)
	}
	digest := sha512.Sum512(b)
	if _, err := out.SetUniformBytes(digest[:]); err != nil {
		panic(err)
	}
}

// Sign returns the signature share of this signer for message under the
// commitments in list, and the group commitment. list must be sorted by
// signer and must hold a commitment this signer made and has not used.
func (s *Signer) Sign(message []byte, list []Commitment) (share, groupCommitment [32]byte, err error) {
	n := len(list)
	if n < s.threshold || n > s.signers {
		return share, groupCommitment, ErrList
	}
	own := -1
	var mask uint64
	for i := range list {
		id := list[i].Signer
		if id == 0 || int(id) > s.signers || (i > 0 && id <= list[i-1].Signer) {
			return share, groupCommitment, ErrList
		}
		mask |= 1 << (id - 1)
		if id == s.id {
			own = i
		}
	}
	if own < 0 {
		return share, groupCommitment, ErrNotInList
	}

	// The commitments of the other signers are decoded before the nonce is
	// claimed, so that a malformed list does not use it up.
	var hiding, binding [MaxSigners]edwards25519.Point
	for i := range list {
		if i == own {
			continue
		}
		if _, err := hiding[i].SetBytes(list[i].Hiding[:]); err != nil || hiding[i].Equal(identity) == 1 {
			return share, groupCommitment, ErrPoint
		}
		if _, err := binding[i].SetBytes(list[i].Binding[:]); err != nil || binding[i].Equal(identity) == 1 {
			return share, groupCommitment, ErrPoint
		}
	}
	if err := s.take(list[own].ID, commitmentTag(&list[own])); err != nil {
		return share, groupCommitment, err
	}

	// Binding factors: rho_i = H1(group key || H4(message) || H5(list) || i).
	var encoded [len(contextString) + 3 + MaxSigners*96]byte
	b := append(encoded[:0], contextString...)
	b = append(b, "com"...)
	var identifier [32]byte
	for i := range list {
		identifierScalar(&identifier, list[i].Signer)
		b = append(b, identifier[:]...)
		b = append(b, list[i].Hiding[:]...)
		b = append(b, list[i].Binding[:]...)
	}
	listHash := sha512.Sum512(b)

	var stack [512]byte
	m := append(stack[:0], contextString...)
	m = append(m, "msg"...)
	m = append(m, message...)
	messageHash := sha512.Sum512(m)

	var rho [MaxSigners]edwards25519.Scalar
	for i := range list {
		identifierScalar(&identifier, list[i].Signer)
		hashToScalar(&rho[i], []byte(contextString), []byte("rho"), s.groupKey[:], messageHash[:], listHash[:], identifier[:])
	}

	// Group commitment: the sum over the signers of D_i + rho_i E_i. This
	// signer's part is (d + rho e) B, computed from its nonces in constant
	// time. The other parts are public.
	var d, e, ownNonce edwards25519.Scalar
	s.nonce(&d, list[own].ID, 0)
	s.nonce(&e, list[own].ID, 1)
	ownNonce.MultiplyAdd(&rho[own], &e, &d)
	var sum, term edwards25519.Point
	sum.ScalarBaseMult(&ownNonce)
	for i := range list {
		if i == own {
			continue
		}
		term.VarTimeDoubleScalarBaseMult(&rho[i], &binding[i], zeroScalar)
		sum.Add(&sum, &hiding[i])
		sum.Add(&sum, &term)
	}
	copy(groupCommitment[:], sum.Bytes())

	// Share: d + rho e + lambda c s, with c = H2(R || group key || message).
	var challenge, z edwards25519.Scalar
	hashToScalar(&challenge, groupCommitment[:], s.groupKey[:], message)
	lambda := s.lambda(mask)
	challenge.Multiply(&challenge, &lambda)
	z.MultiplyAdd(&challenge, &s.secret, &ownNonce)
	copy(share[:], z.Bytes())

	d.Set(zeroScalar)
	e.Set(zeroScalar)
	ownNonce.Set(zeroScalar)
	return share, groupCommitment, nil
}

// Aggregate returns the Ed25519 signature made of the shares of every signer
// of a list and the group commitment they reported. The caller verifies the
// signature: a wrong share or a wrong group commitment yields a signature
// that does not verify.
func Aggregate(groupCommitment [32]byte, shares [][32]byte) ([64]byte, error) {
	var signature [64]byte
	var sum, share edwards25519.Scalar
	for i := range shares {
		if _, err := share.SetCanonicalBytes(shares[i][:]); err != nil {
			return signature, errors.New("fastfrost: signature share is not a canonical scalar")
		}
		sum.Add(&sum, &share)
	}
	copy(signature[:32], groupCommitment[:])
	copy(signature[32:], sum.Bytes())
	return signature, nil
}
