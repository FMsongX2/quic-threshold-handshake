# Phase 4 결과: FROST signer와 coordinator의 lock

측정일은 2026년 12월 9일이다. 용어와 기호는 [problem-definition.md](problem-definition.md) 2절을 따른다. 측정 전의 예측은 [worklog.md](worklog.md)의 2026-12-09에 있다. library 수준 시험의 program과 원자료는 `experiments/lock-probe/`에 있고, 표의 값은 `experiments/lock-probe/analyze.py`가 만든 것이다.

## 1. 배경과 질문

[results-phase3-scaling.md](results-phase3-scaling.md)에서 FROST signer는 process 하나에 CPU를 4개 주어도 처리율이 1.05배에 그쳤다. FROST library가 thread에 안전하지 않아서 library 호출 전체를 process 전역 lock 하나로 감쌌고, 한계에서 그 lock의 점유율이 1.00이었다. 그 문서는 signer를 process 여러 개로 나누어 이 한계를 넘었다(CPU 4개에 3.73배). lock 자체는 그대로 두었다.

이 문서는 그 lock을 다룬다. 질문은 다섯이다.

1. lock의 종류를 spinlock 계열로 바꾸면 처리율이 달라지는가.
2. lock이 감싸는 범위를 줄이면 process 하나가 thread 수만큼 확장되는가.
3. 범위를 줄인 뒤에는 무엇이 한계를 정하는가.
4. lock의 종류와 cache line 배치가 처리율을 가르는 조건은 무엇이고, signer는 그 조건에 드는가.
5. coordinator에도 같은 lock이 있다. 이전 측정에서 원인을 가르지 못한 coordinator process 하나의 한계가 이 lock에서 나왔는가.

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

## 4. 결과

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

thread 12개와 16개의 손실에는 두 가지가 겹쳐 있다. thread 수에 비례해 잦아진 collection, 그리고 다른 process와 나눠 쓴 core다. 16개에서 collection을 끄면 쓰지 않은 CPU가 6.2개에서 1.1개로 줄었으므로 대부분은 collection 쪽이다. 다른 process가 없는 16 core에서는 측정하지 못했다.

### 4.6 coordinator가 share를 합치는 계산

coordinator는 signer들의 signature share를 받아 서명 하나로 합친다(`AggregateSignatures`). 이 호출도 같은 process 전역 lock 안에 있었다. 호출은 설정을 읽기만 하고 공유 상태에 쓰지 않으므로, hasher를 고친 library에서는 lock이 필요 없다. 이 호출만 되풀이한 값이다.

| share 수 | lock | thread 1개 | 2개 | 4개 | 8개 |
| --- | --- | --- | --- | --- | --- |
| 2 | 전역 lock | 16,387 ± 40 | 16,172 (0.99) | 16,114 (0.98) | 16,131 (0.98) |
| 2 | 없음 | 16,345 ± 78 | 32,494 (1.99) | 63,874 (3.91) | 123,411 ± 516 (7.55 ± 0.05) |
| 3 | 전역 lock | 11,031 ± 86 | 10,983 (1.00) | 10,922 (0.99) | 10,840 (0.98) |
| 3 | 없음 | 11,007 ± 100 | 21,926 (1.99) | 43,038 (3.91) | 83,399 ± 371 (7.58 ± 0.07) |

share 3개를 합치는 호출은 lock 아래에서 thread 수와 무관하게 초당 약 11,000번이었다. 이전 측정에서 FROST (3, 5)의 coordinator process 하나가 유지한 한계가 초당 9,565개였고, 그때 coordinator는 core 6개 가운데 CPU 2.4개분만 썼다. 한계가 이 lock이 허용하는 횟수의 0.87~0.88배였다는 뜻이다.
