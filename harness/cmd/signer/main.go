// Command qth-signer holds one key share and answers the coordinator.
package main

import (
	"crypto/tls"
	"encoding/json"
	"flag"
	"log"
	"net"
	"os"
	"os/signal"
	"syscall"

	"github.com/FMsongX2/quic-threshold-handshake/harness/internal/tsig"
)

func main() {
	sharePath := flag.String("share", "", "share file written by qth-dealer")
	listen := flag.String("listen", ":7000", "TCP listen address")
	tlsListen := flag.String("tls-listen", ":7001", "TCP listen address of the TLS transport; empty disables it")
	quicListen := flag.String("quic-listen", ":7000", "UDP listen address of the QUIC transport; empty disables it")
	replyDelay := flag.Duration("reply-delay", 0, "time every response is held back, standing in for the round trip to this signer")
	statsPath := flag.String("stats", "", "JSON file for the lock accounting of a FROST signer, written on SIGTERM")
	frostLock := flag.String("frost-lock", tsig.FrostLockCoarse, "lock around the frost library: coarse (one for the process) or fine (the nonce table alone)")
	frostImpl := flag.String("frost-impl", tsig.FrostImplLibrary, "FROST implementation: library, or fast (no lock, no stored nonces, reports the group commitment)")
	flag.Parse()

	share, err := tsig.LoadShare(*sharePath)
	if err != nil {
		log.Fatal(err)
	}
	signer, err := tsig.NewSigner(share)
	if err != nil {
		log.Fatal(err)
	}
	signer.ReplyDelay = *replyDelay
	if err := signer.SetFrostLock(*frostLock); err != nil {
		log.Fatal(err)
	}
	if err := signer.SetFrostImpl(*frostImpl); err != nil {
		log.Fatal(err)
	}
	if *statsPath != "" {
		stop := make(chan os.Signal, 1)
		signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
		go func() {
			<-stop
			raw, _ := json.MarshalIndent(signer.FrostLockStats(), "", "  ")
			if err := os.WriteFile(*statsPath, append(raw, '\n'), 0o644); err != nil {
				log.Fatal(err)
			}
			os.Exit(0)
		}()
	}
	tlsConf, err := tsig.NewSignerTLS()
	if err != nil {
		log.Fatal(err)
	}
	ln, err := net.Listen("tcp", *listen)
	if err != nil {
		log.Fatal(err)
	}
	if *tlsListen != "" {
		secure, err := tls.Listen("tcp", *tlsListen, tlsConf)
		if err != nil {
			log.Fatal(err)
		}
		go func() { log.Fatal(signer.Serve(secure)) }()
	}
	if *quicListen != "" {
		datagrams, err := tsig.ListenQUIC(*quicListen, tlsConf)
		if err != nil {
			log.Fatal(err)
		}
		go func() { log.Fatal(signer.ServeQUIC(datagrams)) }()
	}
	log.Printf("ready listen=%s tls=%s quic=%s scheme=%s id=%d", *listen, *tlsListen, *quicListen, share.Scheme, share.ID)
	log.Fatal(signer.Serve(ln))
}
