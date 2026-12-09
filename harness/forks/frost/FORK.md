# frost, patched for concurrent calls

This directory is `github.com/bytemare/frost` at `v0.0.0-20260616005703-316cadd937fd` (MIT, see `LICENSE`) with the changes of `experiments/lock-probe/frost-fine-grained.patch`. The tests, the examples and the README of the library are left out. `harness/go.mod` replaces the module with this copy.

The library as published keeps three pieces of state that threads share, and none of them is guarded:

| state | change |
| --- | --- |
| one hasher per ciphersuite, shared by the whole process | every hash call makes its own hasher |
| `Signer.NonceCommitments`, the nonces waiting for their `Sign` | a lock held for the map operations alone; `Sign` takes its nonce out of the map (finds and removes it in one locked step) before it computes |
| `Signer.LambdaRegistry`, a cache of interpolation values | a read-write lock, or a snapshot read without a lock when `LambdaCopyOnWrite` is set |

One behaviour differs. When `Sign` rejects a commitment list after it took the nonce, it puts the nonce back. A second `Sign` with the same commitment that arrives in between fails with "unknown commitment" instead of the validation error.

To check the copy against the library's own tests, apply the patch to the published version as `experiments/lock-probe/setup.sh` does and run `go test ./tests/...` there.
