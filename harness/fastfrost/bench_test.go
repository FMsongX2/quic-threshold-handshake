package fastfrost_test

import (
	"testing"

	"github.com/bytemare/frost"

	"github.com/FMsongX2/quic-threshold-handshake/harness/fastfrost"
)

func benchmark(b *testing.B, threshold int, fast bool) {
	g := deal(b, threshold, threshold, fastfrost.Options{})
	message := make([]byte, 130)
	b.ReportAllocs()
	if fast {
		list := make([]fastfrost.Commitment, threshold)
		for i := 1; i < threshold; i++ {
			list[i] = g.fast[i].Commit()
		}
		for b.Loop() {
			list[0] = g.fast[0].Commit()
			if _, _, err := g.fast[0].Sign(message, list); err != nil {
				b.Fatal(err)
			}
		}
		return
	}
	list := make(frost.CommitmentList, threshold)
	for i := 1; i < threshold; i++ {
		list[i] = g.library[i].Commit()
	}
	for b.Loop() {
		list[0] = g.library[0].Commit()
		if _, err := g.library[0].Sign(message, list); err != nil {
			b.Fatal(err)
		}
	}
}

func BenchmarkLibrary2(b *testing.B) { benchmark(b, 2, false) }
func BenchmarkFast2(b *testing.B)    { benchmark(b, 2, true) }
func BenchmarkLibrary3(b *testing.B) { benchmark(b, 3, false) }
func BenchmarkFast3(b *testing.B)    { benchmark(b, 3, true) }
