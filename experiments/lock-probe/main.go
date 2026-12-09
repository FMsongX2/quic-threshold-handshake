// Command bench measures throughput under different locking schemes.
//
//	bench signer   signatures per second one FROST signer answers when
//	               several threads call it. One signature costs the signer one
//	               Commit and one Sign, as in the signer service.
//	bench table    register-and-take pairs per second on a table shaped like
//	               the signer's nonce table, with a fixed amount of unshared
//	               work between the two operations.
//	bench aggregate
//	               aggregations per second: the step a coordinator runs on
//	               the signature shares of a quorum.
//
// One invocation measures one cell and prints one CSV row. Pin the process
// with taskset; the thread count sets GOMAXPROCS and the number of workers.
package main

import (
	"flag"
	"fmt"
	"os"
	"runtime"
	"runtime/metrics"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

type noLock struct{}

func (noLock) Lock()   {}
func (noLock) Unlock() {}

func cpuSeconds() float64 {
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err != nil {
		panic(err)
	}
	seconds := func(tv syscall.Timeval) float64 { return float64(tv.Sec) + float64(tv.Usec)/1e6 }
	return seconds(usage.Utime) + seconds(usage.Stime)
}

type result struct {
	perSecond float64
	cpus      float64
	gcCycles  uint32
	// gcPaused is the share of the measured time the garbage collector had
	// every thread stopped. gcCPUs and idleCPUs are the CPUs the collector
	// used and the CPUs the runtime left idle, as the runtime estimates
	// them.
	gcPaused, gcCPUs, idleCPUs float64
}

// runtimeSeconds reads the runtime's totals of garbage collection CPU time
// and idle CPU time.
func runtimeSeconds() (gc, idle float64) {
	samples := []metrics.Sample{{Name: "/cpu/classes/gc/total:cpu-seconds"}, {Name: "/cpu/classes/idle:cpu-seconds"}}
	metrics.Read(samples)
	return samples[0].Value.Float64(), samples[1].Value.Float64()
}

// measure runs one worker per thread for the given time. A worker calls step
// in a loop; step reports whether it completed one unit of work.
func measure(threads int, duration time.Duration, worker func(w int) (step func())) result {
	runtime.GOMAXPROCS(threads)
	var stop atomic.Bool
	counts := make([]int64, threads*8) // one counter per worker, a cache line apart
	var group sync.WaitGroup
	ready := make(chan struct{})
	for w := range threads {
		step := worker(w)
		group.Add(1)
		go func() {
			defer group.Done()
			<-ready
			for !stop.Load() {
				step()
				counts[w*8]++
			}
		}()
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	gcBefore, idleBefore := runtimeSeconds()
	cpuBefore, started := cpuSeconds(), time.Now()
	close(ready)
	time.Sleep(duration)
	stop.Store(true)
	group.Wait()
	elapsed := time.Since(started).Seconds()
	cpus := (cpuSeconds() - cpuBefore) / elapsed
	gcAfter, idleAfter := runtimeSeconds()
	runtime.ReadMemStats(&after)
	var total int64
	for w := range threads {
		total += counts[w*8]
	}
	return result{
		perSecond: float64(total) / elapsed, cpus: cpus, gcCycles: after.NumGC - before.NumGC,
		gcPaused: float64(after.PauseTotalNs-before.PauseTotalNs) / 1e9 / elapsed,
		gcCPUs:   (gcAfter - gcBefore) / elapsed, idleCPUs: (idleAfter - idleBefore) / elapsed,
	}
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: bench signer|table|aggregate [flags]")
		os.Exit(2)
	}
	flags := flag.NewFlagSet(os.Args[1], flag.ExitOnError)
	lock := flags.String("lock", "mutex", "mutex, tas, ttas or backoff")
	threads := flags.Int("threads", 1, "worker threads")
	seconds := flags.Float64("seconds", 3, "measured time")
	mode := flags.String("mode", "fine", "signer: coarse, fine, fine-cow, fast or fast-locked; aggregate: coarse, fine or echo")
	quorum := flags.Int("quorum", 3, "aggregate: signers whose shares are combined")
	impl := flags.String("impl", "single", "table: single, striped, striped-packed, syncmap or slots")
	workNs := flags.Int64("work-ns", 0, "table: unshared work between register and take")
	_ = flags.Parse(os.Args[2:])
	duration := time.Duration(*seconds * float64(time.Second))

	var r result
	switch os.Args[1] {
	case "signer":
		if *mode == "fast" || *mode == "fast-locked" {
			r = runFast(*mode, *threads, duration)
		} else {
			r = runSigner(*mode, *lock, *threads, duration)
		}
	case "table":
		r = runTable(*impl, *lock, *threads, time.Duration(*workNs), duration)
	case "aggregate":
		if *mode == "echo" {
			r = runEcho(*quorum, *threads, duration)
		} else {
			r = runAggregate(*mode, *lock, *quorum, *threads, duration)
		}
	default:
		fmt.Fprintln(os.Stderr, "unknown command", os.Args[1])
		os.Exit(2)
	}
	fmt.Printf("%.0f,%.3f,%d,%.4f,%.3f,%.3f\n", r.perSecond, r.cpus, r.gcCycles, r.gcPaused, r.gcCPUs, r.idleCPUs)
}
