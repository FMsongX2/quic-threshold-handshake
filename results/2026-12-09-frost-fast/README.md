# 2026-12-09 frost fast

`harness/campaigns/fast.sh`가 만든 기록이다. FROST signer와 coordinator의 네 방식(coarse, fine, fast-signer, fast)에서 서명과 handshake의 한계를 측정했다. 방식의 뜻과 분석은 [docs/results-phase4-locks.md](../../docs/results-phase4-locks.md) 6.3절에 있다.

## 회차

run1~run5를 17:53~20:33에 측정했고 모두 요약에 넣었다.

```
python3 harness/analyze_scaling.py results/2026-12-09-frost-fast/run{1,2,3,4,5}
```

모든 회차에 조건을 시작하기 전의 1분 load average가 12를 넘은 조건이 있다(회차별 최대 13.6~16.8). 같은 campaign의 바로 앞 조건이 CPU를 16개분 가까이 쓴 뒤다. 측정을 시작하기 전의 load average는 0.04였다. 회차를 빼는 규칙은 미리 정하지 않았고 빼지 않았다.

## 기록의 축소와 file

[2026-12-09-frost-lock](../2026-12-09-frost-lock/README.md)과 같다. `meta.json`과 `*.limit.json`에 `frost_impl`(library, fast-signer, fast)이 더 있다. fine, fast-signer, fast 단계의 `signer-N-B.stats.json`에서 `hold_ns`는 요청이 signer의 계산 안에 머문 시간이고, 이 값으로 계산한 `lock_busy` 열은 lock의 점유율이 아니다.
