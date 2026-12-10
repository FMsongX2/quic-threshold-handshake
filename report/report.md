# Improving the Throughput of a Threshold-Signing QUIC Server

**Narrowing Lock Scope and Removing Shared State in a Multicore Signer**

## Abstract

A QUIC server that splits its certificate private key across multiple signers using threshold signatures must sign every handshake, so signer throughput governs handshake latency under load. Our earlier implementation wrapped a thread-unsafe FROST library in a single global lock, and signer throughput grew only 1.05× when scaling from one to four CPUs. We analyze and remove this bottleneck using techniques covered in the course: locks, contention, cache lines, and lock-free structures. The limiting factor was lock scope rather than lock type; once we narrowed lock scope, the shared heap and a redundant coordinator computation became the next bottlenecks. After removing them, one signer on a 16-core host reached 271,624 signatures per second with 16 threads, up from 8,668 (31×), for a speedup of 14.88 over one thread. This 31× gain factors into narrowing lock scope (9.86×), eliminating heap allocation (1.48×), adopting a lock-free structure (1.03×), and an arithmetic change unrelated to the course (2.09×). At the service level, signing throughput for one coordinator process rose 3.85× and handshake throughput rose 1.62×; near the highest arrival rate the original configuration could sustain, median handshake latency fell from 41.2–54.9 ms to 20.9–21.0 ms.

## 1. Introduction

A QUIC server signs with its certificate private key on every handshake [1,2]. Threshold signatures split the key among n signers so that at least t must cooperate to produce a signature. Compromising one server no longer leaks the key, but every handshake now requires computation at the signers. The key metric is therefore signer throughput (signatures completed per second); requests arriving above this limit queue up and add to handshake latency. This work falls under the course project's system-optimization category and aims to raise signer throughput on a single multicore server.

In our earlier implementation, the sustained throughput of a FROST [3,4] signer rose only from 7,091 to 7,422 signatures per second (1.05×) when scaling from one to four CPUs. Because the Go FROST library [5] is not thread-safe, we wrapped every call into it in a single process-wide lock; at the throughput limit, this lock remained held throughout the measurement. We therefore need a signer whose throughput scales with thread count.

The project topic is "optimizing the handshake-latency trade-off of key-distributed signing across sub-servers under various QUIC implementations and network and system environments." Our presentation covered the network side: geographic placement of signers. For a service restricted to keeping its private key in one region (Canada), splitting the key across signers in nine regions and signing with the three nearest responses (t = 3) reduced mean connection time across nine user locations from 122.9 ms to 77.0 ms, or 37.4% (Figure 1). This reduction held at 37.0–37.6% across four QUIC implementations (quic-go, quiche, s2n-quic, aioquic). However, the three locations on the same continent as the key became slower, and when the key may be replicated across three continents, an unsplit server is faster (45.2 ms mean). Those latencies were measured one connection at a time. Under load, waiting time at a signer adds directly to handshake latency, so this paper addresses the remaining axis (the system environment) through signer throughput.

![Connection time by user location](figures/placement.png)

Figure 1. Median connection time by user location (quic-go, 200 connections per location) for a server keeping its key in one region (Canada) versus splitting it among signers in nine regions with the three nearest signing.

Applying lectures 4–8 of the course (shared counters, mutual exclusion, concurrent objects, spinlocks and contention, and from locks to lock-free) [6], we make three contributions. First, we vary lock type (TAS, TTAS, Backoff) and lock scope independently, showing that once lock scope is narrowed, the shared heap and a redundant coordinator computation become the remaining bottlenecks. Second, we implement a FROST signer that stores no nonces, marks commitments as used with a single lock-free compare-and-swap, and performs no heap allocations. Third, we eliminate the coordinator's serial section by letting it reuse a value already computed by the signers.

## 2. Background

### 2.1 System

Figure 2 shows the system structure. The front server terminates QUIC connections and, on every handshake, requests a signature from the in-process coordinator. The coordinator sends a request to t signers, each holding one key share, and combines the returned signature shares into a single signature.

![System structure](figures/system.png)

Figure 2. System structure. Shaded components are modified in this work.

### 2.2 FROST Signing and Nonces

FROST signs in two steps: Commit and Sign. In Commit, a signer generates two one-time secret nonces and sends their commitments to the coordinator. In Sign, upon receiving the message and the list of participants' commitments, the signer derives a point called the group commitment from that list and computes its signature share from its nonces and key share. Our system runs Commit ahead of time, so only Sign runs during a handshake.

Signing two different messages with the same nonce reveals the key share. A signer must therefore guarantee that each commitment is used by Sign at most once: when several threads call Sign with the same commitment concurrently, exactly one may succeed. We take this as the correctness condition of the nonce data structure.

### 2.3 Shared State in the Original Implementation

Table 1 lists the state shared across threads in the FROST library. Because none of this state is synchronized, the original implementation wrapped every library call in both the signer and the coordinator in a single global lock, holding it across the entire signature computation (about 0.12 ms).

| Shared state | Used by |
| :--- | :--- |
| A hash object shared by the whole process | Every hash computation |
| The nonce table, a map that keeps the nonces made by Commit until Sign uses them | Commit, Sign |
| The interpolation-coefficient cache, a map of values computed once per set of participants | Sign |

Table 1. State shared between threads in the FROST library.

The thread-safety issue with the shared hash object has already been reported to the library [5]. This paper addresses the other two entries and the bottlenecks that emerge once the global lock is removed.

### 2.4 Relation to the Course

Table 2 maps each part of this paper to the course lecture it applies.

| Lecture | Where it is applied |
| :--- | :--- |
| 3. Parallelism | All results are reported as speedup over the number of threads, together with efficiency (speedup divided by the number of threads). |
| 4. Shared Counter | Drawing commitment numbers from a shared counter is compared with handing them out in per-thread blocks (Section 5.1). |
| 5. Mutual Exclusion | The scope of the global (coarse-grained) lock is narrowed to the nonce table (fine-grained) (Section 4.1). |
| 6. Concurrent Objects | "A commitment is used at most once" is the correctness condition of the nonce table; lookup and removal form one atomic, linearizable take operation (Sections 4.1 and 5.1). |
| 7. Spinlocks and Contention | TAS, TTAS and Backoff locks are implemented and compared, and the cost of different locks sharing a cache line (false sharing) is measured (Section 4.2). |
| 8. From Lock to Lock-free | The nonce table is replaced with a lock-free structure built on compare-and-swap (Section 5.1). |

Table 2. Course lectures applied in this paper.

## 3. Methodology

We ran all measurements at two levels on an AMD Ryzen 9 9950X3D (16 cores, 32 logical CPUs with SMT) under Ubuntu 26.04 (Linux 7.0) with Go 1.27.2.

At the library level, multiple threads invoke a single signer. Each unit of work is one Commit and one Sign call in FROST (2, 2) with Ed25519. We pinned the process to physical cores with `taskset` (one core per thread); each condition ran for 3 s and was repeated five times, with condition order shuffled in each repetition.

At the service level, the coordinator and signers run as separate processes connected over QUIC. Requests arrived at a fixed rate for 10 s; sustained throughput is the highest arrival rate with no failures and no latency growth, found five times per configuration by narrowing the rate to a 4% interval.

Reported values are the mean of five runs with 95% Student's t confidence intervals. Speedup with p threads is throughput relative to one thread, and efficiency is speedup divided by p. During the measurements in Sections 4.1 and 4.2 and the GC-setting experiment in Section 4.3, another user's process on the same host used about one CPU, and at times up to 1.9. Sections 4.1 and 4.2 therefore report only up to eight threads, where spare cores remained. All other measurements ran on an otherwise idle host.

## 4. Bottleneck Analysis

### 4.1 Lock Type versus Lock Scope

To test whether the global lock type matters, we compared Go's `sync.Mutex` (which spins briefly before parking the thread) against the TAS, TTAS, and Backoff locks from lecture 7 [6,7]. We then narrowed lock scope by creating the hash object per call and locking only the nonce-table map operations. Because separating lookup and removal in Sign could allow two threads to obtain the same nonce, Sign performs both as a single locked take operation and computes the signature outside the lock. Table 3 shows the results.

| Structure | Lock | 1 thread | 4 | 8 | Speedup (8) | CPUs used (8) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Global lock | `sync.Mutex` | 8,575 | 8,500 | 8,487 | 0.99 | 1.06 |
| Global lock | TAS | 8,495 | 8,524 | 8,478 | 1.00 | 7.97 |
| Global lock | TTAS | 8,567 | 8,432 | 8,342 | 0.97 | 7.99 |
| Global lock | Backoff | 8,558 | 8,456 | 8,365 | 0.98 | 7.98 |
| Lock on nonce table only | `sync.Mutex` | 8,496 | 33,313 | 64,678 | 7.61 | 7.92 |

Table 3. Signer throughput (signatures per second) by lock type and scope.

Changing the global lock type did not affect throughput: because the critical section spans the entire signature computation, only one signature executes at a time regardless of how threads wait. The three spinlocks (TAS, TTAS, Backoff) kept waiting threads spinning, consuming one CPU per thread with no gain. In contrast, narrowing lock scope to the nonce table achieved a speedup of 7.61 with eight threads (0.95 efficiency). With this structure, replacing the lock with TAS, TTAS, or Backoff left eight-thread throughput at 64,513–64,678 signatures per second, within 0.3% across all four locks. Improving throughput therefore requires narrowing lock scope rather than changing lock type.

### 4.2 When Lock Type and Cache-Line Layout Matter

To determine when lock type matters, we measured a microbenchmark repeating only the two nonce-table operations (insert, and lookup-and-remove); one pair takes about 29 ns on one thread.

Under a single table-wide lock, throughput declined as threads were added (Figure 3(a)). With eight threads, the three spinlocks processed 2.92 million (Backoff), 2.76 million (TTAS), and 1.98 million (TAS) pairs per second, matching the ordering in lecture 7. Partitioning the table into 64 parts, each with its own lock, raised eight-thread throughput to 57.7 million pairs per second, 3.9× the single-lock rate of 14.9 million (Figure 3(b)). Placing the 64 locks contiguously in memory reduced throughput by 14% for `sync.Mutex` and 36% for TTAS. Because the 95% confidence intervals of the two layouts overlap for `sync.Mutex`, that difference is inconclusive; for TTAS they do not. When distinct locks share a cache line, updating one invalidates the cached copy held by threads reading another (false sharing); we attribute TTAS's larger drop to more of its locks fitting in one cache line.

![Throughput and speedup of the nonce-table operations](figures/lockkinds.png)

Figure 3. Nonce-table operations alone. (a) Throughput versus thread count under a single table-wide lock (log scale). (b) Eight-thread throughput by lock count and layout; "padded" places each lock on its own cache line. (c) Eight-thread speedup with unshared work inserted between the two table operations; the dotted line shows ideal speedup (8).

In Figure 3(c), with 1 µs of work between the two operations, speedup ranged from 3.11 to 5.36 depending on lock type, compared with 7.96–7.97 at 10 µs and 7.99–8.00 at 100 µs. Lock type thus matters only below a threshold between 1 µs and 10 µs of work. Because one signature takes about 117 µs (more than ten times longer), changing the nonce-table lock in Section 4.1 had no effect.

### 4.3 Beyond Eight Threads: The Shared Heap

With the lock narrowed to the nonce table, speedup reached 7.52 with eight threads but only 9.28 with 12 and 9.79 with 16 (Section 6.1). With 16 threads, the process used only 11.0 of its 16 CPUs (Figure 4(a)): individual threads did not slow down; rather, CPUs sat idle.

The cause was garbage collection (GC) [8]. Because the library allocates heap objects on every signature and all threads share a single heap, collection frequency scaled with thread count, reaching 316 per second with 16 threads. Raising the GC trigger (`GOGC=400`) alone increased 16-thread throughput by 1.42×, and disabling GC raised speedup to 13.83 (Figure 4(b); both values were measured while the other user's process was running). Once lock scope was narrowed, scaling beyond eight threads was limited not by locking but by the shared heap; the signer must eliminate per-signature heap allocation.

![GC and CPU use](figures/collection.png)

Figure 4. CPU utilization and GC with the lock narrowed to the nonce table. (a) CPUs used by the process and collections per second versus thread count. (b) 16-thread throughput by GC setting. Error bars show 95% confidence intervals.

### 4.4 The Serial Section of the Coordinator

The coordinator also recomputed the group commitment under the same global lock when combining signature shares. Measured in isolation under that lock, this computation ran about 11,000 times per second (for three signature shares) regardless of thread count. In our earlier measurements, one coordinator process could not exceed 9,540 signatures per second while using only 2.4 of its 6 cores. Because 9,540 is 0.87 of what the lock admits, this global lock was the coordinator's bottleneck.

Moreover, the group commitment computed in this serial section equals the value each of the t signers has already computed; removing this recomputation eliminates the serial section altogether.

## 5. Design

Guided by this analysis, we implemented a new signer, `fastfrost`. It produces the signature shares specified in RFC 9591 [3], differing only in where state is stored and how values are computed. Figure 5 compares one Sign call across the two existing structures and the new design.

![One Sign call in the three structures](figures/structures.png)

Figure 5. One Sign call under the global lock, with the lock narrowed to the nonce table, and in the new design. Segment lengths are proportional to single-thread computation time, except that the take and CAS segments are drawn longer than to scale.

### 5.1 A Lock-Free Use Mark without Stored Nonces

The existing structures store nonces in a lock-protected map. The new design stores none: each commitment receives a number, and the signer derives its two nonces by hashing the process's secret seed, the key share, and that number. It does so once in Commit and again in Sign.

The only remaining shared state, whether a number has been used, lives in an array of slots. Number i maps to slot `i mod W`, and each slot packs the number and a used bit into one word. Sign claims a number with a single compare-and-swap (CAS):

```go
func (s *Signer) take(id uint64) bool {
    slot := &s.slots[id & s.mask]
    fresh := id << 1                 // number id, not yet used
    return slot.state.CompareAndSwap(fresh, fresh|1)
}
```

When multiple threads call Sign with the same commitment, exactly one CAS succeeds. Because the claim takes effect at that single CAS (its linearization point), the correctness condition in Section 2.2 holds under any interleaving of Sign calls. Numbers are never reused, so a used slot never returns to the unused state for the same number, preventing the ABA problem. Without a lock, no thread waits. A commitment expires once issued numbers advance by W (about one million by default).

Because the counter issuing commitment numbers is a single word updated by every thread (the shared-counter problem of lecture 4), each thread draws numbers in blocks of 64. On the nonce-table operations alone, two threads achieved 0.63 of single-thread throughput when updating the counter every time, versus 0.95 with blocks of 64 (Figure 6).

![Throughput of the nonce-table structures](figures/slotrates.png)

Figure 6. Throughput of the nonce-table operations alone by structure, comparing lock-based maps and the slot array. Error bars show 95% confidence intervals.

### 5.2 No Heap Allocation

Every value used by Commit and Sign has a fixed size and lives on the stack. A call therefore makes zero heap allocations and triggers no GC.

### 5.3 A Coordinator That Reuses the Group Commitment

Each signer now returns its computed group commitment alongside its signature share. The coordinator checks that the returned group commitments match and sums the signature shares to form the signature, eliminating both its serial section and the elliptic-curve operations that recomputed the group commitment. As before, the coordinator still verifies the final signature with the standard library, catching any wrong value from a signer.

### 5.4 Arithmetic

When computing the group commitment, the other signers' terms are public, so we use variable-time multiplication for them. Speeding up FROST this way is known [9]; because it is not a course technique, Section 6.2 reports its effect separately.

## 6. Evaluation

We compare the three structures in Figure 5: the original implementation (global lock), the fine-grained lock (Section 4.1) that fixes only the library's shared state and narrows locking to the nonce table, and the proposed design (Section 5). Table 4 maps each claim to its evaluation experiment.

| Claim | Experiment | Section |
| :--- | :--- | :--- |
| Signer throughput scales with the number of threads. | Throughput of the three structures with 1–16 threads | 6.1 |
| The contribution of each change can be separated. | Throughput with 16 threads, changing one thing at a time | 6.2 |
| The gain appears in service-level throughput and handshake latency. | Sustained throughput and latency by signer CPUs, configuration and arrival rate | 6.3 |
| Signatures remain correct. | Signature verification and concurrent-call tests | 6.4 |

Table 4. Claims and the experiments that test them.

### 6.1 Signer Scalability

Figure 7(a) and Table 5 show single-signer throughput across thread counts. With 16 threads, the proposed design processed 271,624 signatures per second, a speedup of 14.88 (0.93 efficiency), using all 16 CPUs with no garbage collection.

![Throughput of one signer](figures/scaling.png)

Figure 7. Single-signer throughput. (a) Throughput across thread counts for the three structures; dotted lines show linear scaling from one-thread throughput. (b) 16-thread throughput with changes applied one at a time; the factor above each bar is relative to the previous step. Error bars show 95% confidence intervals.

| Structure | 1 thread | 8 | 16 | S(8) | S(16) | E(16) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Global lock | 8,741 ± 57 | 8,614 ± 29 | 8,668 ± 31 | 0.99 | 0.99 | 0.06 |
| Fine-grained lock | 8,731 ± 57 | 65,635 ± 495 | 85,497 ± 7,651 | 7.52 | 9.79 | 0.61 |
| Proposed design | 18,254 ± 69 | 140,025 ± 534 | 271,624 ± 248 | 7.67 | 14.88 | 0.93 |

Table 5. Single-signer throughput (signatures per second). S(p) and E(p) denote speedup and efficiency with p threads.

### 6.2 Breaking Down the Gain

Figure 7(b) breaks down 16-thread throughput step by step: from 8,668 signatures per second under the global lock to 85,497 (9.86×) with the lock narrowed to the nonce table, 264,266 (3.09×) after removing heap allocation and changing the arithmetic, and 271,624 (1.03×) with the lock-free use mark. The third bar represents the proposed design with only the use mark reverted to `sync.Mutex` and a map.

The 3.09× gain at the third step is the product of two factors: a 2.09× single-thread gain from the arithmetic change, and a 1.48× rise in 16-thread speedup (from 9.79 to 14.50) from eliminating heap allocation. The lock-free use mark changed throughput by at most 0.2% up to eight threads, 6.7% with 12, and 2.8% with 16. That locking makes only a small difference (and only from 12 threads onward) matches the threshold found in Section 4.2: even in the proposed design, one signature takes about 55 µs, well above that threshold.

### 6.3 Service Throughput and Handshake Latency

We evaluated four service-level configurations: coarse is the original structure (global lock, one signer process per CPU); fine uses the fine-grained lock; fast-signer replaces only the signer with the proposed design; and fast also replaces the coordinator. From fine onward, the signer runs as a single process.

For FROST (2, 2), sustained signer throughput with 1, 2, and 4 CPUs was 7,219, 14,219, and 27,309 signatures per second for fine (a speedup of 3.78 with 4 CPUs) and 16,242, 30,728, and 60,216 for fast (3.71). At equal CPU counts, fast achieved 2.16–2.25× the throughput of fine. The original single-process structure on 4 CPUs reached 7,480 signatures per second, so fast achieved 8.1× under the same condition.

| Measurement | coarse | fine | fast-signer | fast | fast/coarse |
| :--- | ---: | ---: | ---: | ---: | ---: |
| (2, 2) signing | 14,867 ± 75 | 26,224 ± 323 | 53,861 ± 983 | 57,234 ± 288 | 3.85× |
| (3, 5) signing | 9,835 ± 167 | 10,774 ± 133 | 20,105 ± 908 | 19,330 ± 1,584 | 1.97× |
| (3, 5) handshake | 6,803 ± 77 | 8,371 ± 94 | 8,544 ± 42 | 11,008 ± 54 | 1.62× |

Table 6. Sustained service-level throughput (signatures or handshakes per second). The pairs are FROST (t, n). Signing was measured with one coordinator process and handshakes with one front server.

Table 6 shows the bottleneck shifting across configurations. In both signing measurements, the signer was the bottleneck, so throughput rose sharply with fast-signer. Although fast cut the coordinator's CPU time per signature from 0.24 ms to 0.10 ms in the (2, 2) measurement, its throughput was only 6% higher than fast-signer, or the same.

The handshake measurement showed the opposite: fast-signer gained only 2% over fine, whereas fast gained 1.29× over fast-signer. Here, the bottleneck is front-server CPU (5.7–5.8 of its 6 threads in use); because the coordinator runs inside the front-server process, CPU time saved in the coordinator became available to handshakes.

Figure 8 plots handshake latency against arrival rate. We configured round-trip delays to the five signers at 5, 5, 20, 20, and 80 ms and used the three fastest responses, so low-load latency is governed by the 20 ms round trip to the third-fastest signer. Accordingly, below 5,000 handshakes per second, median latency was 20.8–21.3 ms across all four configurations, rising from queueing as arrival rate approached each configuration's sustained throughput. Near the highest rate coarse could sustain (6,242–6,908 per second), its median reached 41.2–54.9 ms; at comparable rates (6,158–6,950 per second), fast stayed at 20.9–21.0 ms and remained at or below 25.9 ms up to 9,489 per second. Removing locks and shared state thus not only raises throughput but also widens the arrival-rate range over which signer queueing adds no latency to handshakes. Even below 5,000 per second, coarse had a 99th-percentile latency of 47.2–50.9 ms, higher than the other three configurations (22.4–31.3 ms).

![Handshake latency against arrival rate](figures/latency.png)

Figure 8. Handshake latency versus arrival rate for FROST (3, 5). (a) Median and (b) 99th percentile on log scales. Each point represents one 10 s measurement; hollow points indicate unsustained rates.

### 6.4 Correctness

We verified correctness with three tests. First, signature shares from the new signer passed share-by-share verification in the original library against each signer's public key share. Second, among 16 concurrent Sign calls with the same commitment, exactly one succeeded, and an expired commitment was rejected. Third, all 200 signatures produced concurrently by the service passed standard-library verification, and the Go race detector reported no data races.

## 7. Discussion

The lock-free use mark did not affect signer throughput up to eight threads. Even on the nonce-table operations alone (Figure 6), the slot array did not scale with thread count: it processed 47.6 million pairs per second with one thread and 47.9 million with eight, presumably because a slot's cache line still moves between threads without a lock. The benefit of the lock-free structure is therefore simplicity rather than throughput: no stored secrets, no map, and no lock waiting.

Narrowing lock scope, the lock designs used here, and variable-time multiplication are all established techniques. Our contribution is measuring, in a real system, when each technique does and does not affect throughput, and building and evaluating a design that eliminates shared state accordingly. Reusing the signers' group commitment in the coordinator appears in neither the FROST specification [3] nor the library [5], though we have not surveyed prior work beyond these.

This work has four limitations. First, all measurements ran over loopback on a single host for 10 s per condition; in the handshake measurement of the fastest configuration, the load-generating client also used nearly all of its CPUs, so 11,008 may underestimate the front server's limit. Second, we did not identify why CPUs go idle under frequent GC beyond 12 threads, or why coarse exhibits high 99th-percentile latency at low load. Third, the new signer supports only Ed25519 and at most 16 signers. Fourth, placement latency was measured one connection at a time, whereas latency under load used fixed round-trip delays to the signers; we did not load the nine-region placement to its limit.

## 8. Conclusion

Table 7 summarizes this work from problem to result.

| Step | Summary |
| :--- | :--- |
| Problem | The throughput of a FROST signer grows only 1.05× with four CPUs. |
| Needed | A narrower lock scope rather than a different lock, no heap allocation per signature, and a coordinator that does not recompute the same value. |
| Design | A CAS use mark with no stored nonces, numbers issued in blocks, stack allocation, and reuse of the group commitment by the coordinator. |
| Experiments | Scalability with 1–16 threads, a step-by-step breakdown, service-level throughput and latency, and correctness tests. |
| Results | 31× signer throughput (speedup 14.88), 3.85× signing throughput, 1.62× handshake throughput, with correctness kept. |

Table 7. Summary from problem to result.

Lock type affected throughput only when a unit of work was shorter than 10 µs, and going lock-free gained just 2.8% with 16 threads. For work as long as a signature, eliminating the shared state itself paid off. As a result, the proposed configuration keeps median handshake latency at about 21 ms, matching low-load latency, even at the highest arrival rate the original configuration could sustain.

## References

[1] J. Iyengar and M. Thomson, "QUIC: A UDP-Based Multiplexed and Secure Transport," RFC 9000, 2021.

[2] M. Thomson and S. Turner, "Using TLS to Secure QUIC," RFC 9001, 2021.

[3] D. Connolly, C. Komlo, I. Goldberg, and C. A. Wood, "The Flexible Round-Optimized Schnorr Threshold (FROST) Protocol for Two-Round Schnorr Signatures," RFC 9591, 2024.

[4] C. Komlo and I. Goldberg, "FROST: Flexible Round-Optimized Schnorr Threshold Signatures," in *Selected Areas in Cryptography (SAC)*, 2020.

[5] D. Bourdrez, "frost: Go implementation of RFC 9591," https://github.com/bytemare/frost. Thread-safety issue reported in pull request #30, 2026.

[6] M. Herlihy, N. Shavit, V. Luchangco, and M. Spear, *The Art of Multiprocessor Programming*, 2nd ed., Morgan Kaufmann, 2020.

[7] T. E. Anderson, "The Performance of Spin Lock Alternatives for Shared-Memory Multiprocessors," *IEEE Transactions on Parallel and Distributed Systems*, vol. 1, no. 1, 1990.

[8] The Go Authors, "A Guide to the Go Garbage Collector." https://go.dev/doc/gc-guide

[9] D. Connolly and C. Gouvêa, "Speeding up FROST with multi-scalar multiplication," Zcash Foundation, 2023. https://zfnd.org/speeding-up-frost-with-multi-scalar-multiplication/
