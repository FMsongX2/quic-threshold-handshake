module qth-lockbench

go 1.26.3

require (
	github.com/FMsongX2/quic-threshold-handshake/harness v0.0.0
	github.com/bytemare/frost v0.0.0-20260616005703-316cadd937fd
)

require (
	filippo.io/edwards25519 v1.2.0 // indirect
	filippo.io/nistec v0.0.4 // indirect
	github.com/bytemare/ecc v0.10.0 // indirect
	github.com/bytemare/hash v0.6.3 // indirect
	github.com/bytemare/secp256k1 v0.5.0 // indirect
	github.com/bytemare/secret-sharing v0.8.1-0.20260608010144-f8126702fd4d // indirect
	github.com/gtank/ristretto255 v0.2.0 // indirect
	golang.org/x/crypto v0.54.0 // indirect
	golang.org/x/sys v0.47.0 // indirect
)

// The signer code under test lives in the harness: the patched copy of the frost library and the fastfrost package.
replace (
	github.com/FMsongX2/quic-threshold-handshake/harness => ../../harness
	github.com/bytemare/frost => ../../harness/forks/frost
)
