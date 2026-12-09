# Phase 4 결과: FROST signer와 coordinator의 lock

측정일은 2026년 12월 9일이다. 용어와 기호는 [problem-definition.md](problem-definition.md) 2절을 따른다. 측정 전의 예측은 [worklog.md](worklog.md)의 2026-12-09에 있다. library 수준 시험의 program과 원자료는 `experiments/lock-probe/`에 있고, 4절의 값은 `experiments/lock-probe/analyze.py`가 만든 것이다. service로 측정한 원자료는 `results/2026-12-09-frost-lock/`에 있고, 5절의 값은 `harness/analyze_scaling.py`가 만든 것이다.

## 1. 배경과 질문

[results-phase3-scaling.md](results-phase3-scaling.md)에서 FROST signer는 process 하나에 CPU를 4개 주어도 처리율이 1.05배에 그쳤다. FROST library가 thread에 안전하지 않아서 library 호출 전체를 process 전역 lock 하나로 감쌌고, 한계에서 그 lock의 점유율이 1.00이었다. 그 문서는 signer를 process 여러 개로 나누어 이 한계를 넘었다(CPU 4개에 3.73배). lock 자체는 그대로 두었다.

이 문서는 그 lock을 다룬다. 질문은 다섯이다.

1. lock의 종류를 spinlock 계열로 바꾸면 처리율이 달라지는가.
2. lock이 감싸는 범위를 줄이면 process 하나가 thread 수만큼 확장되는가.
3. 범위를 줄인 뒤에는 무엇이 한계를 정하는가.
4. lock의 종류와 cache line 배치가 처리율을 가르는 조건은 무엇이고, signer는 그 조건에 드는가.
5. coordinator에도 같은 lock이 있다. 이전 측정에서 원인을 가르지 못한 coordinator process 하나의 한계가 이 lock에서 나왔는가.
6. 위의 측정이 가리킨 곳을 고친 구현은 얼마나 더 나은가.

1~5는 알려진 기법을 이 system에 적용해 측정한 것이다(4절, 5절). library의 공유 hasher 문제는 library 저장소에 이미 보고되어 있었다([bytemare/frost #30](https://github.com/bytemare/frost/pull/30)). 6은 그 측정을 바탕으로 만든 구현의 결과다(6절).

## 2. 구현

### 2.1 library가 공유하는 상태

`github.com/bytemare/frost`(v0.0.0-20260616005703-316cadd937fd)에서 thread가 함께 쓰는 상태는 셋이고, 어느 것도 보호되어 있지 않다.

| 상태 | 쓰이는 곳 | 바꾼 방식 |
| --- | --- | --- |
| ciphersuite마다 하나인 hasher. process 전체가 함께 쓴다. | 모든 hash 계산 | 호출마다 hasher를 새로 만든다. 공유가 없어진다. |
| `Signer.NonceCommitments`. `Commit`이 만든 nonce를 `Sign`이 쓸 때까지 두는 map이다. | `Commit`, `Sign` | lock 하나로 map 연산만 감싼다. |
| `Signer.LambdaRegistry`. 참여자 조합마다 한 번 계산하는 보간 계수의 cache다. | `Sign` | read-write lock. 선택지로, 읽을 때 lock 없이 바뀌지 않는 snapshot을 읽는 방식(copy-on-write)을 두었다. |

hasher가 package 전역이어서 signer service 쪽에서 lock을 나누는 것만으로는 race를 막을 수 없다. 그래서 library를 고쳤다. patch는 `experiments/lock-probe/frost-fine-grained.patch`에, 적용한 복사본은 `harness/forks/frost`에 있다. library 자체의 시험이 patch 뒤에도 통과한다.

### 2.2 nonce를 한 번에 가져오기

FROST에서 같은 nonce로 두 message에 서명하면 key share가 드러난다. 원래의 `Sign`은 nonce를 map에서 찾고, 계산을 마친 뒤에 지운다. 호출 전체가 lock 하나 안에 있을 때는 문제가 없다. 바깥 lock을 없애면 같은 commitment를 든 `Sign` 두 개가 모두 nonce를 찾을 수 있다.

patch한 `Sign`은 lock을 쥔 채 nonce를 찾아서 지우고(take), lock을 놓은 뒤에 계산한다. 같은 commitment로 동시에 온 `Sign` 가운데 하나만 nonce를 얻는다. 시험 program은 조건마다 측정 전에 같은 commitment로 `Sign`을 16개 동시에 불러 하나만 성공하는지 확인하고, `harness/internal/tsig`의 시험이 service 수준에서 서명 200개를 겹쳐 만들어 표준 library로 검증한다. race detector(`go test -race`)에서 경고가 없었다.

동작이 달라진 곳이 하나 있다. `Sign`이 nonce를 가져온 뒤 commitment 검증에 실패하면 nonce를 다시 등록한다. 그 사이에 같은 commitment로 온 다른 `Sign`은 검증 오류가 아닌 "모르는 commitment" 오류로 실패한다.

### 2.3 lock의 종류와 표의 구현

lock은 넷이다. Go의 `sync.Mutex`(잠깐 돌다가 잠든다), test-and-set spinlock(TAS), test-and-test-and-set spinlock(TTAS), TTAS에 exponential backoff를 더한 것이다. backoff는 잠들지 않고 임의의 횟수만큼 빈 반복을 돌며, 횟수의 상한은 1에서 시작해 실패할 때마다 두 배가 되어 1,024까지 간다. Go에는 부를 수 있는 `pause` 명령이 없어서 빈 반복 한 번은 아무도 쓰지 않는 변수를 읽는다.

nonce 표만 떼어 낸 시험에는 표의 구현이 넷이다.

| 이름 | 구조 |
| --- | --- |
| single | map 하나에 lock 하나. patch한 library의 구조다. |
| striped | map 64개에 lock 64개. 식별자의 아래 bit로 고른다. lock마다 cache line을 따로 쓴다. |
| striped-packed | striped와 같되 lock 64개가 memory에 붙어 있다. `sync.Mutex`는 cache line 하나에 8개, spinlock은 16개가 들어간다. |
| `sync.Map` | 표준 library의 동시성 map. 찾아서 지우기가 연산 하나(`LoadAndDelete`)다. |

## 3. 방법

host는 [results-phase3-scaling.md](results-phase3-scaling.md)와 같다(AMD Ryzen 9 9950X3D, 16 core 32 thread). core 0~7과 8~15는 L3 cache가 따로이고 크기가 다르다(96 MB, 32 MB). 조건 하나가 process 하나이고 `taskset`으로 물리 core에 고정했다. thread 수만큼 core 0부터 차례로 주었고, 그 core의 다른 thread는 쓰지 않았다. 따라서 thread 8개까지는 L3 하나 안이고 12개부터 둘에 걸친다.

- 조건마다 다섯 번 측정했다. 한 번의 되풀이가 모든 조건을 한 차례씩 돌고, 되풀이마다 순서를 섞었다.
- 측정 시간은 signer 시험이 3초, 표와 합치는 계산의 시험이 2초다.
- 값은 다섯 번의 평균과 95% 신뢰구간의 반폭(Student-t)이다. 괄호 안의 비는 같은 되풀이의 thread 1개 값에 대한 비의 평균이다.
- 쓴 CPU는 process의 CPU 시간을 측정 시간으로 나눈 값이다.
- signer 시험의 서명 하나는 FROST (2, 2) Ed25519에서 signer 한 명이 하는 `Commit` 하나와 `Sign` 하나다.
- 시험 program은 Go 1.27.2로 만들었다.

host를 다른 사용자와 함께 썼다. 다른 process 하나가 측정 내내 CPU 하나를 썼고 core에 고정되어 있지 않았다. thread 8개 이하의 조건(core 0~7)에서는 그 process가 남은 core에 있을 수 있었고, 12개와 16개 조건은 core를 나눠 썼다. `perf`는 권한이 없어 쓰지 못했다.

## 4. library 수준의 결과

### 4.1 처리율을 바꾼 것은 lock의 범위다

초당 서명 수(thread 1개 대비 비)와 쓴 CPU다.

| 구조, lock | | thread 1개 | 2개 | 4개 | 8개 | 12개 | 16개 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 전역 lock, `sync.Mutex` | 서명 | 8,575 ± 72 | 8,538 (1.00) | 8,500 (0.99) | 8,487 (0.99) | 8,450 (0.99) | 8,396 (0.98) |
| | CPU | 1.00 | 1.03 | 1.05 | 1.06 | 1.07 | 1.08 |
| 전역 lock, TAS | 서명 | 8,495 ± 139 | 8,497 (1.00) | 8,524 (1.00) | 8,478 (1.00) | 7,826 (0.92) | 7,341 (0.86) |
| | CPU | 1.00 | 2.00 | 3.98 | 7.97 | 11.34 | 14.72 |
| 전역 lock, TTAS | 서명 | 8,567 ± 60 | 8,558 (1.00) | 8,432 (0.98) | 8,342 (0.97) | 7,837 (0.91) | 7,119 (0.83) |
| | CPU | 1.00 | 2.00 | 3.99 | 7.99 | 11.49 | 14.57 |
| 전역 lock, backoff | 서명 | 8,558 ± 29 | 8,529 (1.00) | 8,456 (0.99) | 8,365 (0.98) | 7,281 (0.85) | 7,292 (0.85) |
| | CPU | 1.00 | 2.00 | 4.00 | 7.98 | 11.05 | 14.57 |
| nonce 표만 lock, `sync.Mutex` | 서명 | 8,496 ± 50 | 17,089 ± 38 (2.01 ± 0.01) | 33,313 ± 133 (3.92 ± 0.01) | 64,678 ± 240 (7.61 ± 0.07) | 66,673 ± 9,445 (7.85 ± 1.15) | 75,349 ± 3,836 (8.87 ± 0.45) |
| | CPU | 1.00 | 2.00 | 3.98 | 7.92 | 8.60 | 9.92 |

- 전역 lock은 어느 종류로 바꾸어도 thread를 늘린 효과가 없었다. spinlock 셋은 기다리는 thread가 계속 돌아서 thread 수만큼 CPU를 썼고 처리율은 같거나 낮았다. lock을 쥐는 시간이 서명 계산 전체(약 0.12 ms)여서, 기다리는 쪽이 돌든 잠들든 한 번에 하나만 계산한다.
- thread 12개와 16개에서 spinlock은 0.83~0.92배로 내려갔다. `sync.Mutex`는 0.98~0.99배였다. 이 조건은 다른 process와 core를 나눠 쓴다. lock을 쥔 thread가 CPU를 빼앗기면 spinlock에서는 나머지가 돌면서 기다린다.
- lock을 nonce 표로 줄이면 thread 8개까지 7.61 ± 0.07배였다(thread당 0.95). thread 1개의 값은 두 구조가 1% 안에서 같았다.
- 12개부터는 늘지 않았고 값이 크게 흩어졌다. 4.5절에서 다룬다.

### 4.2 signer에서는 lock의 종류가 보이지 않는다

nonce 표만 잠그는 구조에서 lock의 종류를 바꾼 값이다. 마지막 줄은 `LambdaRegistry`를 read lock 없이 snapshot으로 읽는 구조다.

| lock | thread 2개 | 4개 | 8개 | 12개 | 16개 |
| --- | --- | --- | --- | --- | --- |
| `sync.Mutex` | 17,089 ± 38 | 33,313 ± 133 | 64,678 ± 240 | 66,673 ± 9,445 | 75,349 ± 3,836 |
| TAS | 17,111 ± 61 | 33,317 ± 202 | 64,513 ± 571 | 63,939 ± 5,175 | 72,706 ± 4,600 |
| TTAS | 17,072 ± 96 | 33,255 ± 347 | 64,644 ± 133 | 72,068 ± 13,944 | 76,762 ± 6,960 |
| backoff | 16,973 ± 175 | 33,327 ± 76 | 64,669 ± 222 | 71,955 ± 8,296 | 75,368 ± 5,019 |
| `sync.Mutex`, snapshot 읽기 | 16,983 ± 72 | 33,390 ± 185 | 64,654 ± 354 | 65,305 ± 3,480 | 77,069 ± 7,166 |

thread 8개까지 다섯 조건의 평균이 0.8% 안에 있었다(2개 0.8%, 4개 0.4%, 8개 0.3%). 12개와 16개에서는 평균이 6~13% 벌어졌지만 같은 조건 안의 신뢰구간이 그보다 넓어서, 종류의 차이라고 할 수 없다.

read lock은 서명마다 같은 cache line에 쓴다. 그것을 없앤 구조도 차이가 없었다.

### 4.3 표만 측정하면 종류와 배치가 갈린다

nonce 표의 두 연산(등록, 찾아서 지우기)만 되풀이한 값이다. 단위는 초당 백만 쌍이다.

| 구현, lock | thread 1개 | 2개 | 4개 | 8개 | 12개 | 16개 |
| --- | --- | --- | --- | --- | --- | --- |
| single, `sync.Mutex` | 34.0 | 28.9 | 19.6 | 14.9 ± 0.2 | 7.7 | 8.4 |
| single, TAS | 31.3 | 13.4 | 6.4 | 2.0 ± 0.1 | 2.5 | 1.0 |
| single, TTAS | 31.2 | 7.6 | 5.0 | 2.8 ± 0.1 | 1.6 | 1.1 |
| single, backoff | 31.1 | 7.7 | 4.5 | 2.9 ± 0.0 | 1.6 | 1.2 |
| striped, `sync.Mutex` | 34.0 | 29.6 | 41.1 | 57.7 ± 6.9 | 36.0 | 47.4 |
| striped, TTAS | 30.8 | 27.8 | 39.8 | 49.6 ± 4.9 | 36.3 | 32.8 |
| striped-packed, `sync.Mutex` | 34.0 | 27.9 | 38.4 | 49.5 ± 3.6 | 27.4 | 39.4 |
| striped-packed, TTAS | 30.9 | 24.9 | 31.2 | 31.6 ± 5.9 | 16.8 | 15.9 |
| `sync.Map` | 21.4 | 18.9 | 13.2 | 10.8 ± 0.1 | 7.1 | 6.9 |

- lock 하나짜리 표는 thread를 늘릴수록 느려졌다. thread 8개의 처리율은 1개의 0.44배(`sync.Mutex`), 0.09배(TTAS, backoff), 0.06배(TAS)였다. 연산 하나가 약 15 ns여서 lock이 늘 겨뤄진다.
- thread 8개에서 spinlock 셋의 순서는 backoff 2.92 ± 0.04, TTAS 2.76 ± 0.09, TAS 1.98 ± 0.05였다. TAS가 가장 낮았다. backoff와 TTAS의 차이는 6%이고 thread 4개와 12개에서는 backoff가 더 낮았다. 이 backoff의 빈 반복 한 번은 `pause`보다 훨씬 짧아서 물러나는 시간이 짧다.
- thread 2개와 4개에서는 TAS가 TTAS보다 높았다(13.4와 7.6, 6.4와 5.0). 원인은 확인하지 않았다.
- `sync.Mutex`가 가장 높았고 CPU도 적게 썼다(thread 8개에 2.0개분, spinlock은 8.0개분). 기다리는 thread를 재워서 겨루는 수를 줄인다.
- 표를 64개로 나누면 thread 8개에서 single의 3.9배(`sync.Mutex`), 18배(TTAS)가 됐다. 그래도 thread 1개의 1.6~1.7배에 그쳤다. lock을 겨루지 않아도 map과 lock word가 thread 사이를 오간다.
- lock 64개를 memory에 붙여 두면 thread 8개에서 `sync.Mutex`가 14% 낮아졌고(57.7에서 49.5), TTAS가 36% 낮아졌다(49.6에서 31.6). thread 4개에서는 7%와 22%였다. 서로 다른 lock인데 같은 cache line에 있어서 생기는 손실(false sharing)이다. cache line 하나에 더 많이 들어가는 spinlock에서 손실이 컸다.
- `sync.Map`은 넣고 지우기만 하는 이 부하에서 lock 하나짜리 표보다 낮았다.

### 4.4 일이 10 μs를 넘으면 lock의 종류가 보이지 않는다

single 표의 두 연산 사이에 공유하지 않는 일을 넣었다. thread 8개의 처리율이 1개의 몇 배인지를 적는다.

| lock | 일 없음 | 1 μs | 10 μs | 100 μs |
| --- | --- | --- | --- | --- |
| `sync.Mutex` | 0.44 | 5.36 ± 0.03 | 7.97 | 8.00 |
| TAS | 0.06 | 3.11 ± 0.16 | 7.96 | 8.00 |
| TTAS | 0.09 | 3.96 ± 0.15 | 7.97 | 8.00 |
| backoff | 0.09 | 3.88 ± 0.14 | 7.97 | 7.99 |
| `sync.Map` | 0.51 | 3.93 ± 0.12 | 7.88 | 7.99 |

일이 1 μs일 때 네 lock의 처리율은 초당 284만~487만 쌍으로 72% 벌어졌다. 10 μs에서는 78.8만~79.0만 쌍(0.2%), 100 μs에서는 79,825~79,887쌍(0.1%)이었다. 경계는 1 μs와 10 μs 사이에 있다.

signer의 서명 하나는 thread 하나에 약 117 μs다(초당 8,550개). 경계보다 열 배 이상 길다. 4.2절에서 종류가 보이지 않은 까닭이다. lock 하나짜리 표가 감당한 연산은 겨룸이 심할 때 초당 770만 쌍(thread 12개), 겨룸이 없을 때 3,400만 쌍이었다. 이를 thread 하나의 서명 수로 나누면 약 900~4,000이다. 이 signer에서 nonce 표의 lock이 병목이 되려면 core가 그만큼 있어야 한다는 계산이고, 측정한 값은 아니다.

### 4.5 thread 8개 너머: garbage collection과 core 나눠 쓰기

nonce 표만 잠그는 구조는 thread 12개에서 7.85 ± 1.15배, 16개에서 8.87 ± 0.45배였다. 이때 process가 쓴 CPU가 thread 수에 못 미쳤다(8.60, 9.92). thread가 느려진 것이 아니라 CPU를 쓰지 않은 시간이 생겼다.

Go의 garbage collector 설정을 바꿔 다시 측정했다. `GOGC`는 heap이 몇 % 자라면 collection을 시작할지 정한다(기본 100).

| thread | `GOGC` | 초당 서명 | 쓴 CPU | 초당 collection | 모든 thread를 세운 시간의 비율 |
| --- | --- | --- | --- | --- | --- |
| 8 | 100 | 64,278 ± 396 | 7.92 | 152 | 0.004 |
| 8 | off | 64,922 ± 349 | 7.99 | 0 | 0 |
| 12 | 100 | 68,789 ± 13,048 | 8.92 | 223 | 0.031 |
| 12 | 400 | 84,666 ± 4,536 | 10.56 | 46 | 0.007 |
| 12 | 1600 | 89,931 ± 4,459 | 11.15 | 11 | 0.001 |
| 12 | off | 92,598 ± 3,284 | 11.53 | 0 | 0 |
| 16 | 100 | 73,422 ± 4,976 | 9.76 | 295 | 0.061 |
| 16 | 400 | 104,111 ± 6,300 | 13.19 | 57 | 0.013 |
| 16 | 1600 | 114,178 ± 3,475 | 14.38 | 14 | 0.002 |
| 16 | off | 117,384 ± 1,906 | 14.93 | 0 | 0 |
| 16 | off, memory limit 1 GiB | 118,293 ± 562 | 14.97 | 1 | 0.000 |

- collection은 thread 수에 비례해 잦아졌다. thread마다 heap을 따로 쓰지 않고 process 하나의 heap을 함께 쓰기 때문이다. thread 16개에서 초당 295번이었다.
- collection을 줄이면 처리율이 올랐다. thread 16개에서 `GOGC` 400이 기본의 1.42배, 1600이 1.56배였고 끈 경우가 1.60배였다. heap의 상한만 정하고 자람의 규칙을 끈 설정은 끈 경우와 같았다. `GOGC`를 끄면 thread 16개가 1개의 13.83 ± 0.07배였다(4.1절의 첫 측정).
- collector가 모든 thread를 세운 시간으로는 이 손실을 설명하지 못한다. thread 16개에서 그 시간은 6%인데 쓰지 않은 CPU는 16개 가운데 6.2개(39%)였다. Go runtime이 쉬었다고 보고한 CPU가 3.5개였고, 나머지 2.7개는 runtime이 돌고 있다고 보았으나 운영체제에서는 CPU를 쓰지 않은 시간이다. 그 내용은 가르지 못했다.
- thread 8개(core 0~7)에서는 `GOGC`가 처리율을 바꾸지 않았다.

core의 위치와 다른 process를 가르는 측정이다. thread 8개이고 `sync.Mutex`다.

| core | 함께 쓴 것 | `GOGC` 100 | 쓴 CPU | `GOGC` off | 쓴 CPU |
| --- | --- | --- | --- | --- | --- |
| 0~7 | 없음 | 64,384 ± 621 | 7.89 | 65,167 ± 260 | 8.00 |
| 0~7 | 같은 core에 고정한 빈 반복 process 하나 | 53,000 ± 691 | 6.57 | 57,551 ± 901 | 7.03 |
| 8~15 | 다른 사용자의 process(추정) | 52,998 ± 584 | 6.57 | 59,967 ± 1,446 | 7.39 |
| 4~11 | 다른 사용자의 process(추정) | 49,655 ± 7,514 | 6.26 | 60,829 ± 3,997 | 7.50 |

- core 8~15의 값은 L3 cache가 달라서가 아니었다. core 0~7에 빈 반복 process 하나를 함께 돌리자 같은 값이 나왔다(53,000개와 52,998개, 쓴 CPU 6.57개). thread 1개의 처리율은 core 0과 core 8이 같았다(8,496개와 8,584개).
- core를 나눠 쓸 때의 손실은 collection이 잦을수록 컸다. 빈 반복 하나와 core 8개를 나눠 쓰면 `GOGC` off에서 0.88배, 400에서 0.87배, 100에서 0.82배였다. thread 9개가 core 8개를 고르게 나누면 0.89배다.
- 다른 사용자의 process가 어느 core에 있었는지는 기록하지 않았다. core 8~15와 4~11의 줄은 값이 빈 반복 조건과 같다는 데서 나온 추정이다.

thread 12개와 16개의 손실에는 두 가지가 겹쳐 있다. thread 수에 비례해 잦아진 collection, 그리고 다른 process와 나눠 쓴 core다. 16개에서 collection을 끄면 쓰지 않은 CPU가 6.2개에서 1.1개로 줄었으므로 대부분은 collection 쪽이다. 뒤에 다른 process가 없는 상태에서 같은 구조를 다시 측정했고(6.2절), 그때에도 thread 12개에 9.28 ± 1.47배, 16개에 9.79 ± 0.89배였으며 CPU 1.9개분과 5.0개분을 쓰지 않았다. 손실은 다른 process가 없어도 생긴다.

### 4.6 coordinator가 share를 합치는 계산

coordinator는 signer들의 signature share를 받아 서명 하나로 합친다(`AggregateSignatures`). 이 호출도 같은 process 전역 lock 안에 있었다. 호출은 설정을 읽기만 하고 공유 상태에 쓰지 않으므로, hasher를 고친 library에서는 lock이 필요 없다. 이 호출만 되풀이한 값이다.

| share 수 | lock | thread 1개 | 2개 | 4개 | 8개 |
| --- | --- | --- | --- | --- | --- |
| 2 | 전역 lock | 16,387 ± 40 | 16,172 (0.99) | 16,114 (0.98) | 16,131 (0.98) |
| 2 | 없음 | 16,345 ± 78 | 32,494 (1.99) | 63,874 (3.91) | 123,411 ± 516 (7.55 ± 0.05) |
| 3 | 전역 lock | 11,031 ± 86 | 10,983 (1.00) | 10,922 (0.99) | 10,840 (0.98) |
| 3 | 없음 | 11,007 ± 100 | 21,926 (1.99) | 43,038 (3.91) | 83,399 ± 371 (7.58 ± 0.07) |

share 3개를 합치는 호출은 lock 아래에서 thread 수와 무관하게 초당 약 11,000번이었다. 이전 측정에서 FROST (3, 5)의 coordinator process 하나가 유지한 한계가 초당 9,565개였고, 그때 coordinator는 core 6개 가운데 CPU 2.4개분만 썼다. 한계가 이 lock이 허용하는 횟수의 0.87~0.88배였다는 뜻이다.

## 5. service에 넣은 결과

### 5.1 구현과 단계

signer service와 coordinator에 lock의 범위를 고르는 선택지를 넣었다(`-frost-lock coarse|fine`). coarse는 이전과 같이 process 전역 lock 하나로 library 호출을 감싼다. fine은 바깥 lock을 쥐지 않는다. signer에서는 library가 nonce 표만 잠그고, coordinator에서는 합치는 호출이 lock 없이 돈다. 기본값은 coarse다.

측정은 [results-phase3-scaling.md](results-phase3-scaling.md)와 같은 host, 같은 CPU 배치, 같은 한계 탐색으로 했다(`harness/campaigns/locks.sh`). 한계는 10초 동안 유지된 가장 높은 rate다. 다섯 회차의 평균과 95% 신뢰구간의 반폭을 적는다. 비는 같은 회차 안의 비의 평균이다. 실행 file은 이전과 같이 Go 1.27.2로 만들었다.

| 단계 | 요청 | 구성 |
| --- | --- | --- |
| base | 서명, coordinator process 8개 | FROST (2, 2). signer가 process 하나에 CPU 1, 2, 4개. coarse에서는 CPU 4개에 process 4개도. |
| onecoord | 서명, coordinator process 하나(core 8개) | FROST (2, 2). signer마다 CPU 4개에 process 4개. |
| coord | 서명, coordinator process 하나(core 6개) | FROST (3, 5) fastest, 지연 5/5/20/20/80 ms. signer마다 CPU 2개에 process 둘. fine에서는 process 하나도. |
| front | handshake, quic-go front server(core 3개) | coord와 같다. coordinator는 front server process 안에 있다. |

### 5.2 signer: process를 나누지 않아도 CPU 수만큼 확장된다

FROST (2, 2), coordinator process 8개의 서명 한계다.

| lock | signer의 구성 | 초당 서명 | CPU 1개 대비 | 서명당 signer CPU 시간 |
| --- | --- | --- | --- | --- |
| coarse | process 하나, CPU 1개 | 7,182 ± 100 | 1.00 | 0.144 ms |
| coarse | process 하나, CPU 2개 | 7,371 ± 395 | 1.03 ± 0.05 | 0.159 ms |
| coarse | process 하나, CPU 4개 | 7,480 ± 132 | 1.04 ± 0.02 | 0.173 ms |
| coarse | process 4개, CPU 4개 | 27,040 ± 524 | 3.76 ± 0.05 | 0.157 ms |
| fine | process 하나, CPU 1개 | 7,080 ± 412 | 1.00 | 0.144 ms |
| fine | process 하나, CPU 2개 | 14,149 ± 243 | 2.00 ± 0.11 | 0.143 ms |
| fine | process 하나, CPU 4개 | 26,504 ± 1,232 | 3.75 ± 0.30 | 0.149 ms |

- coarse의 값은 이전 측정(7,091개, 7,422개, 7,422개, 26,432개)과 2.3% 안에서 같았다.
- fine은 process 하나로 CPU 4개에 3.75 ± 0.30배였다. 같은 CPU 4개에서 coarse의 process 하나보다 3.54 ± 0.14배 높았고, process를 4개로 나눈 구성의 0.98 ± 0.04배였다.
- 서명당 signer의 CPU 시간은 CPU 4개에서 0.149 ms로 1개일 때보다 4% 길었다. CPU 4개 가운데 3.91개분을 썼다.
- fine의 CPU 1개 값에는 낮은 회차가 하나 있다(6,488개, 나머지는 7,192~7,248개). 그 회차를 분모로 쓴 비가 커서 신뢰구간이 넓다.

process를 나눈 구성은 한 서명의 commitment와 sign 요청을 같은 process로 보내야 했다. nonce가 commitment를 만든 process에만 있기 때문이다. process 하나에서는 nonce 표를 모든 thread가 함께 쓰므로 그 제약이 없다.

### 5.3 coordinator: 가르지 못했던 서명 한계는 같은 lock이었다

| 단계 | lock | signer의 구성 | 한계 | coarse 대비 | coordinator 또는 front server가 쓴 CPU | 가장 바쁜 signer가 쓴 CPU |
| --- | --- | --- | --- | --- | --- | --- |
| onecoord | coarse | process 4개 | 14,158 ± 693 | 1.00 | 2.65 | 2.13 / 4 |
| onecoord | fine | process 4개 | 27,207 ± 335 | 1.92 ± 0.08 | 5.91 | 3.88 / 4 |
| coord | coarse | process 둘 | 9,540 ± 192 | 1.00 | 2.37 | 1.75 / 2 |
| coord | fine | process 둘 | 11,334 ± 153 | 1.19 ± 0.02 | 3.52 | 2.02 / 2 |
| coord | fine | process 하나 | 10,665 ± 190 | 1.12 ± 0.02 | 3.39 | 1.93 / 2 |
| front | coarse | process 둘 | 6,602 ± 369 | 1.00 | 4.47 | 1.24 / 2 |
| front | fine | process 둘 | 7,711 ± 951 | 1.17 ± 0.09 | 5.43 | 1.40 / 2 |
| front | fine | process 하나 | 8,001 ± 320 | 1.21 ± 0.03 | 5.61 | 1.46 / 2 |

- coordinator process 하나의 한계는 coarse에서 lock이 정했다. FROST (2, 2)의 14,158개와 (3, 5)의 9,540개는 4.6절에서 share 2개와 3개를 lock 아래에서 합친 횟수(약 16,200번, 약 11,000번)의 0.86~0.88배다. 이때 coordinator는 CPU를 2.4~2.7개분만 썼고 signer도 한계가 아니었다.
- lock을 없애면 FROST (2, 2)에서 coordinator process 하나가 27,207 ± 335개를 유지했다(1.92 ± 0.08배). coordinator process를 8개 쓴 구성의 한계(27,040개)와 같고, 이때 한계는 signer의 CPU다(4개 가운데 3.88개).
- FROST (3, 5) fastest는 11,334 ± 153개가 됐다(1.19 ± 0.02배). 이전 측정에서 coordinator process를 둘로 늘렸을 때의 값(11,024 ± 150개)과 같은 수준이고, 가장 바쁜 signer가 CPU 2개를 모두 썼다.
- handshake의 한계는 1.17 ± 0.09배(process 둘), 1.21 ± 0.03배(process 하나)가 됐다. front server가 thread 6개 가운데 5.4~5.6개분을 썼고 signer는 CPU 2개 가운데 1.4~1.5개분을 썼다. 한계가 front server의 CPU로 옮겨 갔다. coarse의 handshake 한계(6,602개)는 lock이 허용하는 횟수의 0.60배여서, 그 한계를 lock만으로 설명할 수는 없다. lock을 기다리는 시간과 front server의 CPU가 함께 정한 것으로 보이고, 둘의 몫은 가르지 않았다.
- fine에서 signer를 process 하나로 둔 구성은 process 둘인 구성에 비해 서명에서 0.94 ± 0.02배, handshake에서 1.04 ± 0.11배였다.

### 5.4 회차를 고르는 규칙에 대한 확인

이전 측정은 조건을 시작하기 전의 1분 load average가 12를 넘은 조건이 있는 회차를 뺐다. 이번에는 그 규칙을 미리 정하지 않았고 다섯 회차를 모두 썼다. 그 규칙을 적용하면 run2와 run4가 빠진다(최대 13.8, 13.3). 12를 넘은 조건은 모두 fine 단계에 있고 같은 campaign의 바로 앞 조건이 CPU를 더 쓴 뒤였다. 남는 세 회차로 계산한 비는 다음과 같고, 판정이 달라지는 것은 없다.

| 비 | 다섯 회차 | run1, run3, run5 |
| --- | --- | --- |
| base, fine: CPU 4개 / CPU 1개 | 3.75 ± 0.30 | 3.62 ± 0.39 |
| base, CPU 4개: fine의 process 하나 / coarse의 process 4개 | 0.98 ± 0.04 | 0.96 ± 0.07 |
| onecoord: fine / coarse | 1.92 ± 0.08 | 1.90 ± 0.07 |
| coord: fine / coarse | 1.19 ± 0.02 | 1.18 ± 0.04 |
| coord, fine: process 하나 / process 둘 | 0.94 ± 0.02 | 0.95 ± 0.00 |
| front: fine / coarse (process 둘) | 1.17 ± 0.09 | 1.18 ± 0.15 |
| front: fine의 process 하나 / coarse | 1.21 ± 0.03 | 1.20 ± 0.04 |

## 6. 공유를 없앤 구현

### 6.1 설계

4절과 5절이 가리킨 것은 넷이다. nonce 표의 lock은 한계가 아니다. thread 8개 너머의 한계는 thread들이 함께 쓰는 heap이다. coordinator는 signer들이 이미 계산한 group commitment를 다시 계산한다. 나머지는 계산 자체다. 이 넷을 고친 signer를 `harness/fastfrost`에 만들었다. RFC 9591의 FROST(Ed25519, SHA-512)이고, 만드는 signature share는 RFC가 정한 값 그대로다. 달라진 것은 상태를 두는 곳과 계산 방법이다.

| 바꾼 것 | 내용 |
| --- | --- |
| nonce를 저장하지 않는다 | commitment마다 번호를 주고, nonce 둘을 process의 비밀 seed, key share, 번호에서 hash로 유도한다. commitment를 만들 때 한 번, 서명할 때 한 번 더 계산한다. 표에 넣을 비밀이 없다. |
| lock 없는 사용 표시 | commitment마다 word 둘을 둔다. 하나는 번호와 사용 여부이고 하나는 commitment의 tag다. `Sign`은 compare-and-swap 한 번으로 번호를 차지하므로, 같은 commitment를 든 호출 가운데 하나만 서명한다. 번호를 slot 수로 나눈 나머지가 slot의 위치이고, slot 수만큼 새 번호가 나가면 옛 commitment는 만료된다. |
| 함께 쓰는 counter를 줄인다 | 번호를 thread마다 64개씩 받아 쓴다. |
| heap 할당 없음 | 호출 하나가 쓰는 값을 모두 stack에 둔다. |
| group commitment의 계산 | signer 자신의 몫 D + ρE는 nonce에서 (d + ρe)B로 한 번에 계산한다. 비밀 값이므로 constant-time fixed-base 곱셈이다. 다른 signer의 몫은 공개 값이므로 variable-time 곱셈을 쓴다. |
| coordinator가 다시 계산하지 않는다 | signer가 share와 함께 자기가 계산한 group commitment를 돌려준다. coordinator는 그 값이 signer마다 같은지 보고 share를 더해 서명을 만든다. commitment는 점으로 풀지 않고 받은 byte 그대로 signer에게 넘긴다. 합친 서명은 이전처럼 표준 library로 검증하므로, signer가 틀린 값을 주면 검증이 실패한다. signer들의 값이 서로 다르면 이전 방식으로 계산한다. |

알려진 것과 아닌 것을 나눈다. variable-time 곱셈으로 FROST를 빠르게 하는 것은 알려져 있다(Zcash Foundation, "Speeding up FROST with multi-scalar multiplication", 2023). nonce를 유도하는 방식도 다른 구현에 있다. coordinator가 signer의 group commitment를 받아 쓰는 것, 그리고 이 다섯을 thread가 서로 쓰는 memory가 없도록 묶은 것은 찾아본 범위에서 같은 것을 찾지 못했다. 찾아본 범위는 검색 몇 번이다.

확인한 것은 다음과 같다(`harness/fastfrost`와 `harness/internal/tsig`의 시험).

- signature share를 frost library가 signer의 public key share로 하나씩 검증한다. fastfrost signer와 library signer를 한 session에 섞은 경우도 통과한다.
- 같은 commitment로 동시에 부른 `Sign` 16개 가운데 하나만 성공한다.
- 자기 commitment가 바뀐 list와 형식이 틀린 list는 거절하고, 그때 commitment를 소모하지 않는다.
- 만료된 commitment는 거절한다.
- `Commit`과 `Sign`의 heap 할당이 0이다.
- service에서 서명 200개를 겹쳐 만들어 표준 library로 검증한다. race detector에서 경고가 없다.

### 6.2 library 수준

4.1절과 같은 시험이다. 이 측정 때에는 host에 다른 process가 없었다(그 밖의 CPU 사용 0.23개분 이하). fast-locked는 fastfrost에서 사용 표시만 `sync.Mutex`와 map으로 바꾼 것이다. fastfrost는 다른 signer의 commitment를 `Sign`마다 byte에서 풀고, library 쪽 시험은 이미 푼 값을 받는다. 그만큼 fastfrost에 불리한 비교다.

| 구현 | thread 1개 | 2개 | 4개 | 8개 | 12개 | 16개 |
| --- | --- | --- | --- | --- | --- | --- |
| library, 전역 lock | 8,741 ± 57 | 8,658 (0.99) | 8,634 (0.99) | 8,614 (0.99) | 8,688 (0.99) | 8,668 (0.99) |
| library, nonce 표만 lock | 8,731 ± 57 | 17,336 (1.99) | 33,939 (3.89) | 65,635 ± 495 (7.52 ± 0.03) | 80,970 ± 12,554 (9.28 ± 1.47) | 85,497 ± 7,651 (9.79 ± 0.89) |
| fast-locked | 18,228 ± 69 | 36,237 (1.99) | 71,585 (3.93) | 139,790 ± 699 (7.67 ± 0.06) | 194,573 ± 7,028 (10.68 ± 0.42) | 264,266 ± 3,351 (14.50 ± 0.20) |
| fastfrost | 18,254 ± 69 | 36,300 (1.99) | 71,463 (3.91) | 140,025 ± 534 (7.67 ± 0.04) | 207,517 ± 1,226 (11.37 ± 0.09) | 271,624 ± 248 (14.88 ± 0.06) |

- thread 16개에서 fastfrost는 초당 271,624개로, nonce 표만 잠근 library의 3.18배, 전역 lock의 31배다.
- fastfrost는 thread 16개까지 CPU를 모두 썼고(16.00개분) collection이 한 번도 없었다. nonce 표만 잠근 library는 thread 16개에서 collection이 초당 316번이었고 CPU를 11.0개분만 썼다.
- 얻은 것을 나누면 다음과 같다. thread 1개의 2.09배는 계산 방법에서 왔다. thread 16개에서 1개 대비 비가 9.79배에서 14.88배로 오른 것(1.52배)은 heap을 쓰지 않는 데서 왔다. 둘을 곱하면 3.18배다.
- lock 없는 사용 표시는 thread 8개까지 차이를 만들지 않았다(fast-locked와 0.2% 안). 12개에서 6.7%, 16개에서 2.8% 높았다. fast-locked는 그때 CPU를 0.8개분, 0.3개분 쓰지 않았다.

사용 표시만 떼어 측정한 값이다(4.3절의 시험, 초당 백만 쌍). slots는 fastfrost의 구조이고 slots-counter는 번호를 매번 함께 쓰는 counter에서 받는 것이다.

| 구현 | thread 1개 | 2개 | 4개 | 8개 | 12개 | 16개 |
| --- | --- | --- | --- | --- | --- | --- |
| single, `sync.Mutex` | 34.7 | 28.6 | 19.6 | 14.4 ± 0.9 | 7.2 | 8.5 |
| striped, `sync.Mutex` | 34.6 | 33.0 | 42.3 | 56.7 ± 5.7 | 31.6 | 45.2 ± 15.0 |
| slots-counter | 49.0 | 30.7 | 32.2 | 37.6 ± 2.3 | 23.1 | 26.5 |
| slots | 47.6 | 45.1 ± 8.4 | 48.3 ± 5.9 | 47.9 ± 19.1 | 37.1 ± 3.9 | 42.8 ± 6.7 |

- slot 표는 thread 1개에서 map과 lock의 1.37배였고, thread 8개에서 lock 하나짜리 표의 3.3배였다.
- thread를 늘려도 slot 표의 처리율은 오르지 않았다. lock은 없지만 slot을 다음 바퀴에 다른 thread가 쓰므로 cache line이 thread 사이를 오간다. 64개로 나눈 lock 표보다 높지 않았다.
- 번호를 함께 쓰는 counter에서 받으면 thread 2개에서 0.63배로 내려갔다. 64개씩 받으면 0.95배였다.
- 이 차이들은 연산 하나가 수십 ns일 때의 것이다. signer의 서명 하나는 fastfrost에서 약 55 μs여서 4.4절의 경계 안쪽에 있다.

coordinator의 계산이다. share 3개를 lock 아래에서 합치면 thread 수와 무관하게 초당 11,081~11,222번, lock 없이 thread 8개에 84,535번이었다. group commitment를 받아 share만 더하면 thread 하나에 초당 1,319만 번이었다.

### 6.3 service

`harness/campaigns/fast.sh`로 측정했다. 방법은 5절과 같고 다섯 회차다. coordinator의 code가 바뀌었으므로(commitment를 byte로 들고 있다) 네 방식을 모두 같은 실행 file로 측정했다.

| 방식 | signer | coordinator |
| --- | --- | --- |
| coarse | library, 전역 lock. CPU가 여럿이면 CPU마다 process | library, 전역 lock |
| fine | library, nonce 표만 lock. process 하나 | library, lock 없음 |
| fast-signer | fastfrost. process 하나 | fine과 같다 |
| fast | fastfrost. process 하나 | group commitment를 받아 쓴다 |

FROST (2, 2), coordinator process 8개의 서명 한계다.

| 방식 | signer의 CPU | 초당 서명 | CPU 1개 대비 | 서명당 signer CPU 시간 |
| --- | --- | --- | --- | --- |
| coarse | 1개 | 7,219 ± 36 | 1.00 | 0.143 ms |
| fine | 1개 | 7,219 ± 36 | 1.00 | 0.143 ms |
| fine | 2개 | 14,219 ± 237 | 1.97 ± 0.03 | 0.142 ms |
| fine | 4개 | 27,309 ± 487 | 3.78 ± 0.05 | 0.147 ms |
| fast | 1개 | 16,242 ± 81 | 1.00 | 0.063 ms |
| fast | 2개 | 30,728 ± 852 | 1.89 ± 0.05 | 0.065 ms |
| fast | 4개 | 60,216 ± 299 | 3.71 ± 0.00 | 0.067 ms |

fast는 같은 CPU에서 fine의 2.25배(1개), 2.16 ± 0.06배(2개), 2.21 ± 0.03배(4개)였다. 5.2절에서 측정한, process 하나에 전역 lock인 구성의 CPU 4개 값(7,480개)에 대해서는 8.1배다.

coordinator process 하나, 그리고 handshake다.

| 단계 | 방식 | 한계 | coarse 대비 | fine 대비 | coordinator 또는 front server가 쓴 CPU | 가장 바쁜 signer가 쓴 CPU |
| --- | --- | --- | --- | --- | --- | --- |
| onecoord, FROST (2, 2) 서명 | coarse | 14,867 ± 75 | 1.00 | | 2.69 | 2.22 / 4 |
| | fine | 26,224 ± 323 | 1.76 ± 0.03 | 1.00 | 6.32 | 3.94 / 4 |
| | fast-signer | 53,861 ± 983 | 3.62 ± 0.06 | 2.05 ± 0.06 | 12.90 | 3.77 / 4 |
| | fast | 57,234 ± 288 | 3.85 ± 0.00 | 2.18 ± 0.03 | 5.96 | 3.95 / 4 |
| coord, FROST (3, 5) fastest 서명 | coarse | 9,835 ± 167 | 1.00 | | 2.33 | 1.79 / 2 |
| | fine | 10,774 ± 133 | 1.10 ± 0.02 | 1.00 | 3.19 | 1.94 / 2 |
| | fast-signer | 20,105 ± 908 | 2.04 ± 0.10 | 1.87 ± 0.10 | 6.48 | 1.86 / 2 |
| | fast | 19,330 ± 1,584 | 1.97 ± 0.17 | 1.79 ± 0.15 | 2.51 | 1.79 / 2 |
| front, FROST (3, 5) fastest handshake | coarse | 6,803 ± 77 | 1.00 | | 4.52 | 1.27 / 2 |
| | fine | 8,371 ± 94 | 1.23 ± 0.00 | 1.00 | 5.78 | 1.52 / 2 |
| | fast-signer | 8,544 ± 42 | 1.26 ± 0.02 | 1.02 ± 0.01 | 5.79 | 0.83 / 2 |
| | fast | 11,008 ± 54 | 1.62 ± 0.02 | 1.32 ± 0.02 | 5.69 | 1.04 / 2 |

- 서명의 한계는 signer가 정했고, signer를 바꾼 만큼 올랐다. FROST (2, 2)에서 coordinator process 하나로 초당 57,234개(coarse의 3.85배), FROST (3, 5) fastest에서 19,330개(1.97배)였다.
- coordinator가 group commitment를 받아 쓰면 서명 하나에 드는 coordinator의 CPU 시간이 0.24 ms에서 0.10 ms로 줄었다(FROST (2, 2), 12.90개분에서 5.96개분). 서명의 한계는 6% 올랐거나(FROST (2, 2)) 그대로였다(FROST (3, 5), 0.96 ± 0.12배). 그 단계의 한계는 signer였다.
- handshake에서는 반대였다. signer만 바꾸면 2%만 올랐고(fine의 1.02배), coordinator까지 바꾸자 1.32 ± 0.02배가 됐다. handshake의 한계는 front server의 CPU이고(thread 6개 가운데 5.7~5.8개분), coordinator는 front server 안에 있다. coordinator의 일을 줄인 것이 handshake에 쓸 CPU가 됐다.
- handshake의 한계는 coarse의 6,803개에서 11,008개가 됐다(1.62 ± 0.02배). 이때 client도 thread 6개 가운데 5.7개분을 썼다. fast의 handshake 한계에는 측정 도구인 client의 한계가 섞였을 수 있다.
- coarse와 fine의 값은 5절의 같은 구성과 5% 안에서 같고 대부분 조금 높다. host에 다른 process가 없었고 coordinator의 code가 바뀌었다. 방식 사이의 비교는 이 절의 값끼리 한다.

이 측정에서는 모든 회차에 조건을 시작하기 전의 1분 load average가 12를 넘은 조건이 있었다(최대 13.6~16.8). 같은 campaign의 바로 앞 조건이 CPU를 16개분 가까이 쓴 뒤다. 측정을 시작하기 전의 load average는 0.04였다. 회차를 빼지 않았다.

## 7. 예측과 판정

측정 전에 적은 예측이다. 1~5는 개발 장비 시험의 예측이고 판정은 [worklog.md](worklog.md)에 있다. 10~12는 개발 장비에서 표 시험을 1초씩 돌려 본 뒤에, 13~17은 측정 host에서 signer 시험을 1초씩 돌려 본 뒤에, 18~21은 앞선 측정의 결과를 본 뒤에, 22~30은 개발 장비에서 fastfrost를 돌려 본 뒤에 적었다.

| 예측 | 결과 | 판정 |
| --- | --- | --- |
| 6. signer, 전역 lock: 어느 lock이든 thread를 늘려도 1.1배 이하다. spinlock은 thread 수만큼 CPU를 쓴다. | 0.83~1.00배. spinlock은 thread 8개에 7.97~7.99개분 | 맞음 |
| 7. signer, nonce 표만 lock(`sync.Mutex`): thread 4, 8, 12개에서 3.6배, 6.8배, 9.6배 이상이다. | 3.92 ± 0.01배, 7.61 ± 0.07배, 7.85 ± 1.15배 | 4개와 8개는 맞음. 12개는 틀림. garbage collection과 core 나눠 쓰기를 예측에 넣지 않았다. |
| 8. signer, nonce 표만 lock: lock 네 종류의 평균 처리율이 thread 12개 이하에서 서로 3% 안이다. | 2, 4, 8개에서 0.8%, 0.2%, 0.3%. 12개에서 13% | 8개까지 맞음. 12개는 범위 밖이지만 조건 안의 신뢰구간(±8~19%)이 더 넓어 종류의 차이로 볼 수 없다. |
| 9. signer: snapshot 읽기 구조와의 차이는 thread 12개 이하에서 2% 안이다. | 2, 4, 8개에서 0.6%, 0.2%, 0.0%. 12개에서 2.1% | 8개까지 맞음. 12개는 신뢰구간 안의 차이다. |
| 10. 표만, single: 어느 lock이든 thread 8개의 처리율이 1개보다 낮다. thread 8개에서 TAS가 가장 낮고 backoff가 TTAS 이상이다. | 0.06~0.44배. TAS 1.98, TTAS 2.76, backoff 2.92(백만 쌍) | 맞음. 다만 thread 4개와 12개에서는 backoff가 TTAS보다 낮았다. |
| 11. 표만: striped는 thread 8개에서 single의 3배 이상이다. striped-packed는 striped보다 10% 이상 낮다. | 3.9배(`sync.Mutex`), 18배(TTAS). 14%, 36% 낮음 | 맞음. thread 4개에서 `sync.Mutex`는 7% 낮았다. |
| 12. 일의 양: 100 μs에서는 lock 네 종류가 3% 안이고 thread 8개가 1개의 7배 이상이다. 10 μs에서는 5% 안이다. 1 μs 이하에서는 10% 넘게 갈린다. | 0.1%와 7.99~8.00배. 0.2%. 72% | 맞음 |
| 13. share 3개를 합치는 호출은 lock 하나 아래에서 thread 수와 무관하게 초당 9,000~11,000개다. lock이 없으면 thread 4개에서 1개의 3.4배 이상이다. | 10,840~11,031개. 3.91배 | 맞음. thread 1개의 값이 범위의 위쪽 끝을 0.3% 넘었다. |
| 14. base: coarse는 이전 값을 5% 안에서 되풀이한다. fine은 process 하나로 CPU 2개에 1.8배 이상, 4개에 3.3배 이상이고, CPU 4개에서 process 4개 구성의 0.9배 이상이다. | 2.3% 안. 2.00 ± 0.11배, 3.75 ± 0.30배, 0.98 ± 0.04배 | 맞음 |
| 15. coord: coarse는 9,565개를 5% 안에서 되풀이한다. fine은 10,800개 이상이다. fine에서 signer가 process 하나인 구성은 process 둘인 구성과 5% 안이다. | 9,540 ± 192개. 11,334 ± 153개. 0.94 ± 0.02배 | 앞의 둘은 맞음. 셋째는 틀림(5.9% 낮았다). |
| 16. onecoord: coarse의 한계는 share 2개를 lock 하나 아래에서 합친 초당 횟수의 0.9~1.0배다. fine은 coarse의 1.5배 이상이다. | 0.86~0.88배. 1.92 ± 0.08배 | 첫째는 틀림. 둘째는 맞음. |
| 17. front: fine의 handshake 한계는 coarse의 1.1배 이상이다. | 1.17 ± 0.09배, 1.21 ± 0.03배 | 맞음. process 둘인 구성은 신뢰구간의 아래 끝이 1.08배다. |
| 18. thread 12개와 16개에서 `GOGC` 400은 기본보다 15% 이상 높고, 1600은 off와 5% 안이다. memory limit 1 GiB 설정도 off와 5% 안이다. | 23%, 42% 높음. 2.9%, 2.7% 낮음. 0.8% 높음 | 맞음 |
| 19. 쉰 CPU는 collector가 모든 thread를 세운 시간으로 설명된다(0.7~1.3배). | 0.12배(12개), 0.16배(16개) | 틀림 |
| 20. core 8~15의 thread 8개는 `GOGC=off`에서 core 0~7의 값과 5% 안이다. | 7.6% 낮음 | 틀림. core를 다른 process와 나눠 쓴 손실이 collection과 무관하게도 있었다. |
| 21. 빈 반복 하나와 core 8개를 나눠 쓰면 `GOGC=off`에서 0.85~0.93배이고 기본 설정에서는 0.80배 이하다. | 0.88배, 0.82배 | 첫째는 맞음. 둘째는 틀림. collection이 손실을 키우기는 했으나 예측보다 작았다. |
| 22. library 수준, thread 1개: fastfrost는 nonce 표만 잠근 library의 1.5배 이상이다. | 2.09배 | 맞음 |
| 23. fastfrost는 collector의 기본 설정에서 thread 8개에 1개의 7.5배 이상, 16개에 13배 이상이다. collection 횟수는 0이다. | 7.67 ± 0.04배, 14.88 ± 0.06배, 0번 | 맞음 |
| 24. fastfrost와 fast-locked의 차이는 thread 8개 이하에서 3% 안이다. | 0.2% 안. 12개에서 6.7%, 16개에서 2.8% | 맞음 |
| 25. 표만: slots는 thread 1개에서 single의 2배 이상이다. thread 8개에서 single의 2배 이상이고 slots-counter보다 높다. | 1.37배. 3.3배, 47.9 ± 19.1과 37.6 ± 2.3(백만 쌍) | 첫째는 틀림. 둘째는 맞음. 셋째는 평균만 높고 신뢰구간이 겹친다. |
| 26. share를 더하기만 하는 계산은 thread 1개에 초당 100만 번 이상이다. | 1,319만 번 | 맞음 |
| 27. service, base: fast는 CPU 1개에서 fine의 1.4배 이상이고 CPU 4개에서 1개의 3.5배 이상이다. 서명당 signer CPU 시간은 0.10 ms 이하다. | 2.25배, 3.71배, 0.063~0.067 ms | 맞음 |
| 28. service, onecoord: fast는 fine의 1.3배 이상이다. coarse는 14,158개의 10% 안이다. | 2.18 ± 0.03배. 14,867개(5.0% 높음) | 맞음 |
| 29. service, coord: fast는 fine의 1.3배 이상이다. | 1.79 ± 0.15배 | 맞음 |
| 30. service, front: fast의 handshake 한계는 fine의 1.15배 이상이고 fast-signer보다 높다. | 1.32 ± 0.02배. 11,008개와 8,544개 | 맞음 |

## 8. 한계

- 4절의 측정은 host를 다른 사용자와 함께 쓴 때의 것이다. thread 12개와 16개의 값은 다른 process와 core를 나눠 쓴 조건이다. 6.2절의 측정 때에는 다른 process가 없었다.
- thread 12개와 16개에서 CPU를 쓰지 않은 시간의 내용을 가르지 못했다. collection을 줄이거나 heap을 쓰지 않으면 사라진다는 것까지만 확인했다. `perf`를 쓸 수 없었다.
- Go의 결과다. `sync.Mutex`는 기다리는 thread를 재우고, spinlock 셋은 goroutine이 CPU를 내놓지 않고 돈다. backoff의 빈 반복은 `pause`가 아니고 그보다 짧다. C로 쓴 수업 숙제의 값과 직접 비교하지 않는다.
- 표 시험은 넣고 지우기만 하고, 식별자가 고르게 퍼져 있으며, stripe 수는 64 하나만 측정했다.
- 4.4절의 "core 900~4,000개"는 측정한 두 값을 나눈 계산이다.
- library의 patch와 fastfrost는 시험으로만 확인했다. 보안 검토를 받은 것이 아니다. patch는 `Sign`이 검증에 실패했을 때의 동작이 원래와 다르다(2.2절).
- fastfrost가 nonce를 유도하는 방식은 RFC 9591의 방식(nonce마다 새 난수)과 다르다. 안전성은 process의 seed가 드러나지 않고 번호가 되풀이되지 않는다는 데 의존한다. variable-time 곱셈은 공개 값에만 쓰지만, 비밀 값의 연산이 constant-time인지는 쓰는 library(`filippo.io/edwards25519`)에 달려 있다.
- fastfrost는 Ed25519만, signer 16명까지만 다룬다. commitment는 번호가 약 100만 개 나아가면 만료된다. message가 약 450 byte를 넘으면 heap을 쓴다.
- coordinator가 받아 쓰는 group commitment는 signer가 틀리게 줄 수 있다. 그때 합친 서명의 검증이 실패하고 서명은 나가지 않는다. 틀린 값을 준 signer를 가려내는 절차는 만들지 않았다.
- service 측정은 이전 단계와 같은 한계가 있다. host 한 대의 loopback이고, 조건은 10초이며, signer의 CPU는 FROST (2, 2)에서 4개, (3, 5)에서 2개까지다.
- service 측정에서 회차를 빼는 규칙을 미리 정하지 않았다(5.4절, 6.3절). fast의 handshake 한계에서는 client가 CPU를 거의 다 썼다.
- hedge, 묶음 요청, signer의 process를 나눈 구성은 fastfrost로 측정하지 않았다.
- lock의 범위를 줄이는 것, 여기서 쓴 lock들, variable-time 곱셈은 알려진 기법이다. 4절과 5절이 더한 것은 이 system에서 그 기법들이 처리율을 바꾸는 곳과 바꾸지 않는 곳을 측정한 값이고, 6절이 더한 것은 그 측정에 따라 공유를 없앤 구현과 그 결과다.

## 9. 설계에 주는 영향

- FROST signer의 한계는 lock의 종류가 아니라 범위에서 나왔다. 전역 lock을 spinlock으로 바꾸면 처리율은 그대로이고 CPU만 thread 수만큼 쓴다. library가 공유하는 상태 셋을 고치면 process 하나가 CPU 4개에서 3.75배가 되고, process를 CPU마다 나눈 구성과 같아진다.
- nonce 표의 lock은 `sync.Mutex` 하나로 충분하다. lock의 종류, 표를 나누는 것, cache line 배치, lock 없는 구조는 두 연산 사이의 일이 10 μs보다 짧을 때 처리율을 갈랐고, 서명 하나는 55~117 μs다. lock을 없앤 것만으로는 thread 8개까지 처리율이 오르지 않았다.
- lock 밖으로 계산을 꺼낼 때에는 nonce를 찾는 일과 지우는 일을 한 번에 해야 한다. 둘이 떨어지면 같은 nonce로 두 번 서명할 수 있다. compare-and-swap 한 번으로도 같은 보장을 얻는다.
- thread 8개 너머에서 처리율을 정한 것은 lock이 아니라 함께 쓰는 heap이었다. `GOGC`를 올리거나 memory limit만 두면 thread 16개에서 1.42~1.60배가 되고, heap을 쓰지 않게 만들면 설정 없이 thread 16개가 1개의 14.88배가 된다.
- coordinator는 signer가 계산한 group commitment를 받아 쓰면 된다. 서명이 한계인 구성에서는 coordinator의 CPU를 절반 아래로 줄이고, front server가 한계인 handshake에서는 한계를 1.29배 올렸다. signer만 빠르게 하는 것은 handshake의 한계를 2%만 올렸다.
- 세 단계를 거친 값은 다음과 같다. signer process 하나에 CPU 4개인 서명 한계가 초당 7,480개에서 27,309개, 60,216개가 됐다. coordinator process 하나의 FROST (2, 2) 서명 한계가 14,867개에서 26,224개, 57,234개가 됐다. FROST (3, 5) fastest의 handshake 한계가 6,803개에서 8,371개, 11,008개가 됐다.
