# 2026-12-09 frost lock

`harness/campaigns/locks.sh`가 만든 기록이다. FROST library를 감싸는 lock의 범위(`-frost-lock coarse|fine`)에 따른 서명과 handshake의 한계를 측정했다. 분석은 [docs/results-phase4-locks.md](../../docs/results-phase4-locks.md)에 있다.

## 회차

run1~run5를 14:54~17:03에 측정했고 모두 요약에 넣었다.

```
python3 harness/analyze_scaling.py results/2026-12-09-frost-lock/run{1,2,3,4,5}
```

이전 측정([2026-11-30-signer-scaling](../2026-11-30-signer-scaling/README.md))은 조건을 시작하기 전의 1분 load average가 12를 넘은 조건이 있는 회차를 뺐다. 이번 측정에는 그 규칙을 미리 정하지 않았다. 그 규칙을 적용하면 run2(최대 13.8)와 run4(최대 13.3)가 빠진다. 12를 넘은 조건 일곱은 모두 fine 단계에 있고, 같은 campaign의 바로 앞 조건이 CPU를 더 많이 쓴 뒤였다. run1, run3, run5만으로 계산한 비는 결과 문서의 5.4절에 함께 적었다.

## 기록의 축소

이전 측정과 같다. rate를 정한 조건의 요청 기록을 `harness/thin_traces.py`로 줄였고, 유지 여부(`verdict.json`), 실패 수와 CPU 시간(`meta.json`), lock의 계측(`signer-N-B.stats.json`)은 줄이기 전에 측정 host에서 모든 기록으로 만든 값이다. `run-*.json`의 작업 directory 경로는 `WORK`로 바꿨다.

## file

- `runN/STAGE/CELL/meta.json`: 조건(`frost_lock` 포함), process별 CPU 시간, signer별 lock 계측의 합.
- `runN/STAGE/CELL/verdict.json`: rate를 정한 조건의 판정.
- `runN/STAGE/NAME.limit.json`: 한 구성의 탐색이 끝난 구간.
- `limits.csv`, `limits-summary.csv`, `rate-cells.csv`: `analyze_scaling.py`의 출력.
- `campaign.log`: script의 출력.

fine 단계의 `signer-N-B.stats.json`에서 `wait_ns`는 0에 가깝고 `hold_ns`는 lock을 쥔 시간이 아니라 요청이 library 안에 머문 시간이다. 요청 여러 개가 함께 머물기 때문에, 이 값으로 계산한 `lock_busy` 열은 1을 넘는다.
