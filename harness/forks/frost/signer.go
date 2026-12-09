// SPDX-License-Identifier: MIT
//
// Copyright (C) 2024 Daniel Bourdrez. All Rights Reserved.
//
// This source code is licensed under the MIT license found in the
// LICENSE file in the root directory of this source tree or at
// https://spdx.org/licenses/MIT.html

package frost

import (
	"encoding/binary"
	"fmt"
	"maps"
	"sync"
	"sync/atomic"

	"github.com/bytemare/ecc"
	"github.com/bytemare/secret-sharing/keys"

	"github.com/bytemare/frost/internal"
)

// NewNonceLock makes the lock that guards a Signer's nonce table. It is a variable so that lock implementations can be
// compared; set it before creating signers.
var NewNonceLock = func() sync.Locker { return new(sync.Mutex) }

// LambdaCopyOnWrite makes Sign read the LambdaRegistry from an immutable snapshot instead of taking a read lock, so
// that the read path writes to no shared memory. Set it before creating signers.
var LambdaCopyOnWrite bool

// lambdaState guards a Signer's LambdaRegistry, which is written the first time a participant group is seen and read
// afterwards. It is held by pointer so that a Signer value can be copied while it is being decoded.
type lambdaState struct {
	// snapshot is a copy of the registry that is never modified after it is stored.
	snapshot atomic.Pointer[internal.LambdaRegistry]
	mu       sync.RWMutex
}

const (
	randomNonceSize        = 32
	randomCommitmentIDSize = 8
)

// SignatureShare represents a Signer's signature share and its identifier.
type SignatureShare struct {
	SignatureShare   *ecc.Scalar `json:"signatureShare"`
	SignerIdentifier uint16      `json:"signerIdentifier"`
	Group            ecc.Group   `json:"group"`
}

// Signer is a participant in a signing group.
type Signer struct {
	// The KeyShare holds the signer's secret and public info, such as keys and identifier.
	KeyShare *keys.KeyShare `json:"keyShare"`

	// LambdaRegistry records all interpolating values for the signers for different combinations of participant
	// groups. Each group makes up a unique polynomial defined by the participants' identifiers. A value will be
	// computed once for the first time a group is encountered, and kept across encodings and decodings of the signer,
	// accelerating subsequent signatures within the same group of signers.
	LambdaRegistry internal.LambdaRegistry `json:"lambdaRegistry"`

	// NonceCommitments maps Nonce and their NonceCommitments to their Commitment's identifier.
	NonceCommitments map[uint64]*Nonce `json:"nonceCommitments"`

	// Configuration is the core FROST setup configuration.
	Configuration *Configuration `json:"configuration"`

	// HidingRandom can be set to force the use its value for HidingNonce generation. This is only encouraged for vector
	// reproduction, but should be left to nil in any production deployments.
	HidingRandom []byte `json:"hidingRandom,omitempty"`

	// HidingRandom can be set to force the use its value for HidingNonce generation. This is only encouraged for vector
	// reproduction, but should be left to nil in any production deployments.
	BindingRandom []byte `json:"bindingRandom,omitempty"`

	// nonceMu guards NonceCommitments. It is held for map operations only, never across group operations.
	nonceMu sync.Locker

	lambdas *lambdaState
}

// Nonce holds the signing nonces and their commitments. The Signer.Commit() method will generate and record a new nonce
// and return the Commitment to that nonce. That Commitment will be used in Signer.Sign() and the associated nonces to
// create a signature share. Note that nonces and their commitments are agnostic of the upcoming message to sign, and
// can therefore be pre-computed and the commitments shared before the signing session, saving a round-trip.
type Nonce struct {
	HidingNonce  *ecc.Scalar `json:"hidingNonce"`
	BindingNonce *ecc.Scalar `json:"bindingNonce"`
	*Commitment  `json:"commitment"`
}

// ClearNonceCommitment zeroes-out the nonces and their commitments, and unregisters the nonce record.
func (s *Signer) ClearNonceCommitment(commitmentID uint64) {
	if nonce := s.takeNonce(commitmentID); nonce != nil {
		nonce.zero()
	}
}

func (n *Nonce) zero() {
	n.HidingNonce.Zero()
	n.BindingNonce.Zero()
	n.HidingNonceCommitment.Identity()
	n.BindingNonceCommitment.Identity()
}

// takeNonce unregisters and returns the nonce record of a commitment, or nil. Lookup and removal happen under one lock
// acquisition, so of several concurrent calls for the same commitment only one gets the nonce.
func (s *Signer) takeNonce(commitmentID uint64) *Nonce {
	s.nonceMu.Lock()
	nonce := s.NonceCommitments[commitmentID]
	delete(s.NonceCommitments, commitmentID)
	s.nonceMu.Unlock()

	return nonce
}

// Identifier returns the Signer's identifier.
func (s *Signer) Identifier() uint16 {
	return s.KeyShare.Identifier()
}

// VerifyCommitmentList checks for the Commitment list integrity and the signer's commitment. This function must not
// return an error for Sign to succeed.
func (s *Signer) VerifyCommitmentList(commitments CommitmentList) error {
	// Validate general consistency of the commitment list.
	if err := s.Configuration.ValidateCommitmentList(commitments); err != nil {
		return fmt.Errorf("invalid list of commitments: %w", err)
	}

	// The signer's id must be among the commitments.
	id := s.KeyShare.Identifier()

	commitment := commitments.Get(id)
	if commitment == nil {
		return fmt.Errorf("signer identifier %d not found in the commitment list", id)
	}

	// Check commitment values for the signer.
	return s.verifyNonces(commitment)
}

// Sign produces a participant's signature share of the message msg. The CommitmentList must contain a Commitment
// produced on a previous call to Commit(). Once the signature share with Sign() is produced, the internal commitment
// and nonces are cleared and another call to Sign() with the same Commitment will return an error.
func (s *Signer) Sign(message []byte, commitments CommitmentList) (*SignatureShare, error) {
	commitments.Sort()

	if err := s.Configuration.ValidateCommitmentList(commitments); err != nil {
		return nil, fmt.Errorf("invalid list of commitments: %w", err)
	}

	id := s.KeyShare.Identifier()

	com := commitments.Get(id)
	if com == nil {
		return nil, fmt.Errorf("signer identifier %d not found in the commitment list", id)
	}

	// From here on this call owns the nonce: no other call can find it.
	nonce := s.takeNonce(com.CommitmentID)
	if nonce == nil {
		return nil, s.unknownCommitment(com)
	}

	if err := s.compareNonces(nonce, com); err != nil {
		// The nonce was not used. Register it again, as the sequential implementation left it in place.
		s.nonceMu.Lock()
		s.NonceCommitments[com.CommitmentID] = nonce
		s.nonceMu.Unlock()

		return nil, err
	}

	groupCommitment, bindingFactors := commitments.groupCommitmentAndBindingFactors(
		s.Configuration.VerificationKey,
		message,
	)

	lambda, err := s.lambda(id, commitments.Participants())
	if err != nil {
		nonce.zero()
		return nil, fmt.Errorf("failed loading lambda registry: %w", err)
	}

	lambdaChall := s.Configuration.challenge(lambda, message, groupCommitment)

	// Compute the signature share: h + b*f + l*s
	bindingFactor := bindingFactors[id]
	sigShare := nonce.HidingNonce.Copy().
		Add(bindingFactor.Multiply(nonce.BindingNonce).
			Add(lambdaChall.Multiply(s.KeyShare.SecretKey())))

	// Clean up values
	nonce.zero()

	return &SignatureShare{
		Group:            s.Configuration.group,
		SignerIdentifier: id,
		SignatureShare:   sigShare,
	}, nil
}

// lambda returns the interpolating value for the participant group. Only the first call for a group writes. The
// others share a read lock or, with LambdaCopyOnWrite, read a snapshot.
func (s *Signer) lambda(id uint16, participants []uint16) (*ecc.Scalar, error) {
	if LambdaCopyOnWrite {
		if snapshot := s.lambdas.snapshot.Load(); snapshot != nil {
			if lambda := snapshot.Get(participants); lambda != nil {
				return lambda, nil
			}
		}
	} else {
		s.lambdas.mu.RLock()
		lambda := s.LambdaRegistry.Get(participants)
		s.lambdas.mu.RUnlock()

		if lambda != nil {
			return lambda, nil
		}
	}

	s.lambdas.mu.Lock()
	defer s.lambdas.mu.Unlock()

	lambda, err := s.LambdaRegistry.GetOrNew(s.Configuration.group, id, participants)
	if err == nil && LambdaCopyOnWrite {
		snapshot := maps.Clone(s.LambdaRegistry)
		s.lambdas.snapshot.Store(&snapshot)
	}

	return lambda, err
}

// Commit generates a signer's nonces and commitment, to be used in the second FROST round. The internal nonce must
// be kept secret, and the returned commitment sent to the signature aggregator.
func (s *Signer) Commit() *Commitment {
	secret := s.KeyShare.SecretKey()
	hn := s.generateNonce(secret, s.HidingRandom)
	bn := s.generateNonce(secret, s.BindingRandom)

	com := &Commitment{
		Group:                  s.Configuration.group,
		SignerID:               s.KeyShare.Identifier(),
		HidingNonceCommitment:  s.Configuration.group.Base().Multiply(hn),
		BindingNonceCommitment: s.Configuration.group.Base().Multiply(bn),
	}

	// The copy is made before the record is registered: afterwards a Sign call may take and zero it.
	out := com.Copy()
	out.CommitmentID = s.registerNonce(&Nonce{HidingNonce: hn, BindingNonce: bn, Commitment: com})

	return out
}

func (s *Signer) generateNonce(secret *ecc.Scalar, random []byte) *ecc.Scalar {
	if random == nil {
		random = internal.RandomBytes(randomNonceSize)
	}

	nonce := internal.H3(s.Configuration.group, internal.Concatenate(random, secret.Encode()))

	return nonce
}

func randomCommitmentID() uint64 {
	return binary.LittleEndian.Uint64(internal.RandomBytes(randomCommitmentIDSize))
}

// registerNonce records the nonce under a fresh commitment identifier and returns the identifier. The random
// identifier is drawn outside the lock; the lock covers the uniqueness check and the insertion.
func (s *Signer) registerNonce(nonce *Nonce) uint64 {
	// In the extremely rare and unlikely case the CSPRNG returns an already registered ID, we try again 128 times max
	// before failing. CSPRNG is a serious issue at which point protocol execution must be stopped.
	for range 128 {
		cid := randomCommitmentID()

		s.nonceMu.Lock()
		_, exists := s.NonceCommitments[cid]
		if !exists {
			nonce.CommitmentID = cid
			s.NonceCommitments[cid] = nonce
		}
		s.nonceMu.Unlock()

		if !exists {
			return cid
		}
	}

	panic("FATAL: CSPRNG could not generate unique commitment identifiers over 128 iterations")
}

func (s *Signer) unknownCommitment(com *Commitment) error {
	return fmt.Errorf(
		"the commitment identifier %d for signer %d in the commitments is unknown to the signer",
		com.CommitmentID,
		s.KeyShare.Identifier(),
	)
}

// verifyNonces holds the lock across lookup and comparison, so that no Sign call takes and zeroes the record meanwhile.
func (s *Signer) verifyNonces(com *Commitment) error {
	s.nonceMu.Lock()
	defer s.nonceMu.Unlock()

	nonces, ok := s.NonceCommitments[com.CommitmentID]
	if !ok {
		return s.unknownCommitment(com)
	}

	return s.compareNonces(nonces, com)
}

func (s *Signer) compareNonces(nonces *Nonce, com *Commitment) error {
	if !nonces.HidingNonceCommitment.Equal(com.HidingNonceCommitment) {
		return fmt.Errorf("invalid hiding nonce in commitment list for signer %d", s.KeyShare.Identifier())
	}

	if !nonces.BindingNonceCommitment.Equal(com.BindingNonceCommitment) {
		return fmt.Errorf("invalid binding nonce in commitment list for signer %d", s.KeyShare.Identifier())
	}

	return nil
}
