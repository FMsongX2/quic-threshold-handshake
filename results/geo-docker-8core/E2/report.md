# 다지역 배치 실험 결과

결과 폴더: `E2` (측정 서버의 결과 폴더 아래)

조건 207개 중 207개를 측정했다.

측정값은 연결 시간(ms)이다. 계산 예측값은 `harness/placement.py`의 모델이다. 둘을 섞지 않았다.

## 구성별 평균과 최댓값

평균과 최댓값은 사용자 위치별 중앙값에서 구했다. 판정은 사용자 위치가 모두 측정된 구성에만 한다.

| 실험 | 구성 | 구현체 | 서명 방식 | 정책 | 손실(%) | 동시 연결 | 구간 | 측정한 위치 | 측정 평균 | 측정 최댓값 | 계산 평균 | 계산 최댓값 | 평균 차이 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E2 | 일반 서버 | quic-go | p256 |  | 0 | 1 |  | 9/9 | 122.4 | 244.0 | 121.1 | 242.5 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | p256 |  | 0 | 1 |  | 9/9 | 65.4 | 121.9 | 64.1 | 120.5 | +1.4 |
| E2 | 일반 서버 복사 3곳 | quic-go | p256 |  | 0 | 1 |  | 9/9 | 44.8 | 89.4 | 43.4 | 88.0 | +1.3 |
| E2 | 쪼갬 t=2 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 51.9 | 89.8 | 50.1 | 88.0 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 56.8 | 94.6 | 50.1 | 88.0 | +6.7 |
| E2 | 쪼갬 t=2 n=3 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 124.9 | 244.6 | 123.1 | 242.5 | +1.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 129.4 | 249.0 | 123.1 | 242.5 | +6.4 |
| E2 | 쪼갬 t=2 n=5 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 72.0 | 122.3 | 69.5 | 120.5 | +2.5 |
| E2 | 쪼갬 t=2 n=5 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 77.3 | 127.2 | 69.5 | 120.5 | +7.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 53.2 | 94.0 | 51.3 | 92.0 | +1.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 58.2 | 99.1 | 51.3 | 92.0 | +6.9 |
| E2 | 쪼갬 t=3 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 76.7 | 94.2 | 74.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 81.7 | 99.3 | 74.7 | 92.0 | +6.9 |
| E2 | 쪼갬 t=3 n=3 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 141.6 | 261.5 | 138.8 | 259.5 | +2.8 |
| E2 | 쪼갬 t=3 n=3 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 146.9 | 266.4 | 138.8 | 259.5 | +8.1 |
| E2 | 쪼갬 t=3 n=5 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 130.8 | 206.5 | 128.3 | 204.5 | +2.5 |
| E2 | 쪼갬 t=3 n=5 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 137.9 | 211.3 | 128.3 | 204.5 | +9.6 |
| E2 | 쪼갬 t=3 n=7 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 87.0 | 146.1 | 85.0 | 144.0 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 92.0 | 151.2 | 85.0 | 144.0 | +7.0 |
| E2 | 쪼갬 t=4 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 120.9 | 184.2 | 118.8 | 182.0 | +2.1 |
| E2 | 쪼갬 t=4 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 127.8 | 189.2 | 118.8 | 182.0 | +9.1 |
| E2 | 쪼갬 t=5 | quic-go | frost-pre | fastest | 0 | 1 |  | 9/9 | 140.8 | 204.3 | 138.7 | 202.0 | +2.2 |
| E2 | 쪼갬 t=5 | quic-go | rsa | fastest | 0 | 1 |  | 9/9 | 148.8 | 214.2 | 138.7 | 202.0 | +10.1 |

## 시간 분해

연결 시간 중앙값을 client 왕복, 서명 지연 중앙값, 나머지로 나눴다. 사용자 위치별 값의 평균이다. 단위는 ms다.
- client 왕복은 쪼갬과 근처 서버는 `L`, 일반 서버는 `L + d`다.
- 일반 서버는 서명 지연이 없다. 0으로 둔다.
- 나머지는 연결 시간 - client 왕복 - 서명 지연이다. 음수가 될 수 있다. 서명 지연 중앙값과 연결 시간 중앙값은 서로 다른 표본의 중앙값이고, 서명 지연에는 예열 연결의 서명이 들어 있기 때문이다. 서명이 client 왕복과 겹쳐 진행되는 부분이 있으면 나머지가 작아진다.
- c는 쪼갬의 서명 지연에서 t번째로 가까운 signer까지의 왕복(계산)을 뺀 값이다. 조각 서명과 합치기에 드는 추가 시간이다. 이기는 조건 `d_(t)(i) + c < d(i, K)`의 c다.

| 실험 | 구성 | 구현체 | 서명 방식 | 정책 | 손실(%) | 동시 연결 | 측정한 위치 | client 왕복 | 서명 지연 | 나머지 | 연결 시간 (합) | c |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E2 | 일반 서버 | quic-go | p256 |  | 0 | 1 | 9/9 | 121.1 | 없음 | 1.4 | 122.4 |  |
| E2 | 일반 서버 복사 2곳 | quic-go | p256 |  | 0 | 1 | 9/9 | 64.1 | 없음 | 1.4 | 65.4 |  |
| E2 | 일반 서버 복사 3곳 | quic-go | p256 |  | 0 | 1 | 9/9 | 43.4 | 없음 | 1.3 | 44.8 |  |
| E2 | 쪼갬 t=2 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 30.6 | 1.3 | 51.9 | 0.5 |
| E2 | 쪼갬 t=2 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 35.5 | 1.3 | 56.8 | 5.4 |
| E2 | 쪼갬 t=2 n=3 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 103.6 | 1.3 | 124.9 | 0.5 |
| E2 | 쪼갬 t=2 n=3 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 108.1 | 1.4 | 129.4 | 5.0 |
| E2 | 쪼갬 t=2 n=5 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 50.3 | 1.7 | 72.0 | 0.8 |
| E2 | 쪼갬 t=2 n=5 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 55.6 | 1.7 | 77.3 | 6.1 |
| E2 | 쪼갬 t=2 n=7 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 31.8 | 1.3 | 53.2 | 0.5 |
| E2 | 쪼갬 t=2 n=7 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 36.8 | 1.4 | 58.2 | 5.6 |
| E2 | 쪼갬 t=3 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 55.4 | 1.4 | 76.7 | 0.6 |
| E2 | 쪼갬 t=3 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 60.3 | 1.4 | 81.7 | 5.6 |
| E2 | 쪼갬 t=3 n=3 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 119.7 | 1.9 | 141.6 | 0.9 |
| E2 | 쪼갬 t=3 n=3 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 125.0 | 1.9 | 146.9 | 6.2 |
| E2 | 쪼갬 t=3 n=5 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 109.1 | 1.7 | 130.8 | 0.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 116.2 | 1.7 | 137.9 | 7.9 |
| E2 | 쪼갬 t=3 n=7 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 65.7 | 1.4 | 87.0 | 0.7 |
| E2 | 쪼갬 t=3 n=7 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 70.7 | 1.4 | 92.0 | 5.7 |
| E2 | 쪼갬 t=4 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 99.5 | 1.4 | 120.9 | 0.8 |
| E2 | 쪼갬 t=4 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 106.5 | 1.3 | 127.8 | 7.7 |
| E2 | 쪼갬 t=5 | quic-go | frost-pre | fastest | 0 | 1 | 9/9 | 20.0 | 119.5 | 1.3 | 140.8 | 0.8 |
| E2 | 쪼갬 t=5 | quic-go | rsa | fastest | 0 | 1 | 9/9 | 20.0 | 127.4 | 1.4 | 148.8 | 8.7 |

## 일반 서버의 인증서 종류

같은 구현체에서 인증서 종류만 바꿨을 때 연결 시간 중앙값의 차이다. 서명 방식이 다른 두 구성을 비교할 때 생기는 오차의 크기를 보여 준다. 단위는 ms다. 값은 측정값이다.

인증서 종류가 둘 이상인 구현체가 없다.

## signer를 둔 지역 수

E2에서 signer를 둔 지역 수 n을 바꾼 결과다. 평균과 최댓값은 사용자 위치별 중앙값에서 구했다. 계산값은 `placement.py signers`와 같은 모델이다. 일반 서버는 쪼갬과 서명 방식이 같은 것과 비교한다.

| 구현체 | 서명 방식 | t | n | 측정한 위치 | 측정 평균(ms) | 측정 최댓값(ms) | 계산 평균(ms) | 계산 최댓값(ms) | 일반 서버 평균(ms) | 일반 서버보다 짧아진 비율 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| quic-go | frost-pre | 2 | 3 | 9/9 | 124.9 | 244.6 | 123.1 | 242.5 | 122.4 | -2.0% |
| quic-go | frost-pre | 2 | 5 | 9/9 | 72.0 | 122.3 | 69.5 | 120.5 | 122.4 | +41.2% |
| quic-go | frost-pre | 2 | 7 | 9/9 | 53.2 | 94.0 | 51.3 | 92.0 | 122.4 | +56.6% |
| quic-go | frost-pre | 2 | 9 | 9/9 | 51.9 | 89.8 | 50.1 | 88.0 | 122.4 | +57.6% |
| quic-go | frost-pre | 3 | 3 | 9/9 | 141.6 | 261.5 | 138.8 | 259.5 | 122.4 | -15.6% |
| quic-go | frost-pre | 3 | 5 | 9/9 | 130.8 | 206.5 | 128.3 | 204.5 | 122.4 | -6.8% |
| quic-go | frost-pre | 3 | 7 | 9/9 | 87.0 | 146.1 | 85.0 | 144.0 | 122.4 | +28.9% |
| quic-go | frost-pre | 3 | 9 | 9/9 | 76.7 | 94.2 | 74.7 | 92.0 | 122.4 | +37.3% |
| quic-go | frost-pre | 4 | 9 | 9/9 | 120.9 | 184.2 | 118.8 | 182.0 | 122.4 | +1.2% |
| quic-go | frost-pre | 5 | 9 | 9/9 | 140.8 | 204.3 | 138.7 | 202.0 | 122.4 | -15.0% |
| quic-go | rsa | 2 | 3 | 9/9 | 129.4 | 249.0 | 123.1 | 242.5 | 122.4 | -5.7% |
| quic-go | rsa | 2 | 5 | 9/9 | 77.3 | 127.2 | 69.5 | 120.5 | 122.4 | +36.8% |
| quic-go | rsa | 2 | 7 | 9/9 | 58.2 | 99.1 | 51.3 | 92.0 | 122.4 | +52.5% |
| quic-go | rsa | 2 | 9 | 9/9 | 56.8 | 94.6 | 50.1 | 88.0 | 122.4 | +53.6% |
| quic-go | rsa | 3 | 3 | 9/9 | 146.9 | 266.4 | 138.8 | 259.5 | 122.4 | -20.0% |
| quic-go | rsa | 3 | 5 | 9/9 | 137.9 | 211.3 | 128.3 | 204.5 | 122.4 | -12.6% |
| quic-go | rsa | 3 | 7 | 9/9 | 92.0 | 151.2 | 85.0 | 144.0 | 122.4 | +24.8% |
| quic-go | rsa | 3 | 9 | 9/9 | 81.7 | 99.3 | 74.7 | 92.0 | 122.4 | +33.3% |
| quic-go | rsa | 4 | 9 | 9/9 | 127.8 | 189.2 | 118.8 | 182.0 | 122.4 | -4.4% |
| quic-go | rsa | 5 | 9 | 9/9 | 148.8 | 214.2 | 138.7 | 202.0 | 122.4 | -21.5% |

# 판정

## E1

기준: 쪼갬(t=3)의 평균이 일반 서버(키 한 곳)의 평균보다 30% 이상 짧다. 측정 중앙값이 계산값과 5 ms 안에서 맞는지도 본다.

E1 결과가 없다.


## E2

기준: 쪼갬 4곳 협력(t=4)의 평균이 일반 서버와 10% 안으로 비슷하다. 5곳 협력(t=5)에서는 일반 서버가 더 빠르다(역전).

| 구현체 | 서명 방식 | 비교한 일반 서버 | 일반 서버 평균(ms) | t=4 평균(ms) | t=5 평균(ms) | t=4와 일반 서버의 차이 | t=4가 10% 안 | t=5에서 역전 | 판정 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| quic-go | frost-pre | p256 (서명 방식이 다르다) | 122.4 | 120.9 | 140.8 | -1.2% | 예 | 예 | 성립 |
| quic-go | rsa | p256 (서명 방식이 다르다) | 122.4 | 127.8 | 148.8 | +4.4% | 예 | 예 | 성립 |

E2 결론: 모든 조건에서 성립했다.

## E3

기준: 여유 signer 1대를 두면 99번째 백분위수(p99)가 여유가 없을 때보다 줄어든다. 손실이 있는 조건(1%와 2%)에서 모든 구현체와 사용자 위치가 줄어야 성립한다.

E3 결과가 없다.


## E5

기준: signer 한 대를 멈춘 뒤에도 성공률이 100%다. 쪼갬은 사용자에게 가장 가까운 signer를, 근처 서버 + 키 서버는 키 서버를 멈춘다. 멈춘 시각 이후에 시작한 연결이 '멈춘 뒤'다. 멈추기 1초 전부터 멈출 때까지 시작한 연결은 서명 도중에 signer가 죽을 수 있어 두 구간에서 뺐다. 판정은 여유 signer를 쓰는 정책(FROST는 hedge, threshold RSA는 first)의 쪼갬에만 한다. fastest는 멈춘 signer를 계속 골라 실패하는 것이 이전 단계의 결과다. 근처 서버 + 키 서버는 실패가 예상이다.

E5 결과가 없다.

## 성공률

E5를 뺀 모든 조건에서 연결 41400회 중 0회가 실패했다.

## 전체 표

표는 `table.csv`와 같다.

| 실험 | 구성 | 구현체 | 사용자 위치 | 서명 방식 | t | 정책 | 손실(%) | 동시 연결 | 구간 | 횟수 | 성공 수 | 연결 시간 중앙값(ms) | 연결 시간 p95(ms) | 연결 시간 p99(ms) | 서명 지연 중앙값(ms) | 계산 예측값(ms) | 측정-예측(ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E2 | 일반 서버 | quic-go | Canada Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.4 | 21.8 | 22.0 |  | 20.0 | +1.4 |
| E2 | 일반 서버 | quic-go | East US | p256 |  |  | 0 | 1 |  | 200 | 200 | 39.1 | 39.7 | 40.0 |  | 38.0 | +1.1 |
| E2 | 일반 서버 | quic-go | France Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 110.4 | 110.9 | 111.1 |  | 109.0 | +1.4 |
| E2 | 일반 서버 | quic-go | Germany West Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 118.4 | 118.8 | 119.2 |  | 117.0 | +1.4 |
| E2 | 일반 서버 | quic-go | Japan East | p256 |  |  | 0 | 1 |  | 200 | 200 | 182.0 | 182.4 | 182.9 |  | 180.5 | +1.5 |
| E2 | 일반 서버 | quic-go | Korea Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 203.3 | 203.7 | 204.5 |  | 202.0 | +1.3 |
| E2 | 일반 서버 | quic-go | North Europe | p256 |  |  | 0 | 1 |  | 200 | 200 | 97.9 | 98.3 | 99.0 |  | 96.5 | +1.4 |
| E2 | 일반 서버 | quic-go | Southeast Asia | p256 |  |  | 0 | 1 |  | 200 | 200 | 244.0 | 244.3 | 244.6 |  | 242.5 | +1.5 |
| E2 | 일반 서버 | quic-go | West US 2 | p256 |  |  | 0 | 1 |  | 200 | 200 | 85.4 | 85.8 | 86.0 |  | 84.0 | +1.4 |
| E2 | 쪼갬 t=2 | quic-go | Canada Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.9 | 40.8 | 42.1 | 18.6 | 38.0 | +1.9 |
| E2 | 쪼갬 t=2 | quic-go | East US | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.9 | 40.9 | 41.8 | 18.6 | 38.0 | +1.9 |
| E2 | 쪼갬 t=2 | quic-go | France Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 33.8 | 34.5 | 35.0 | 12.6 | 32.0 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | Germany West Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 33.8 | 34.9 | 36.0 | 12.6 | 32.0 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | Japan East | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.3 | 52.0 | 53.4 | 30.0 | 49.5 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | Korea Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.2 | 52.5 | 54.0 | 30.0 | 49.5 | +1.7 |
| E2 | 쪼갬 t=2 | quic-go | North Europe | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 41.3 | 42.0 | 44.8 | 20.1 | 39.5 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | Southeast Asia | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 89.8 | 90.4 | 91.2 | 68.5 | 88.0 | +1.8 |
| E2 | 쪼갬 t=2 | quic-go | West US 2 | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 86.0 | 86.8 | 88.3 | 64.6 | 84.0 | +2.0 |
| E2 | 쪼갬 t=2 | quic-go | Canada Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.7 | 45.5 | 47.1 | 23.4 | 38.0 | +6.7 |
| E2 | 쪼갬 t=2 | quic-go | East US | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.9 | 46.2 | 49.0 | 23.6 | 38.0 | +6.9 |
| E2 | 쪼갬 t=2 | quic-go | France Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 38.6 | 39.5 | 40.3 | 17.3 | 32.0 | +6.6 |
| E2 | 쪼갬 t=2 | quic-go | Germany West Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 38.8 | 40.1 | 40.8 | 17.6 | 32.0 | +6.8 |
| E2 | 쪼갬 t=2 | quic-go | Japan East | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 55.6 | 57.0 | 58.1 | 34.1 | 49.5 | +6.1 |
| E2 | 쪼갬 t=2 | quic-go | Korea Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.3 | 57.6 | 58.9 | 35.0 | 49.5 | +6.8 |
| E2 | 쪼갬 t=2 | quic-go | North Europe | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 46.4 | 47.4 | 48.3 | 25.2 | 39.5 | +6.9 |
| E2 | 쪼갬 t=2 | quic-go | Southeast Asia | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 94.6 | 95.9 | 96.5 | 73.4 | 88.0 | +6.6 |
| E2 | 쪼갬 t=2 | quic-go | West US 2 | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 91.1 | 92.2 | 93.9 | 69.7 | 84.0 | +7.1 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Canada Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.8 | 40.5 | 41.3 | 18.6 | 38.0 | +1.8 |
| E2 | 쪼갬 t=2 n=3 | quic-go | East US | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.9 | 40.8 | 42.3 | 18.6 | 38.0 | +1.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | France Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 110.7 | 112.2 | 113.5 | 89.5 | 109.0 | +1.7 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Germany West Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 118.9 | 120.0 | 121.5 | 97.6 | 117.0 | +1.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Japan East | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 182.4 | 183.0 | 184.7 | 161.0 | 180.5 | +1.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Korea Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 203.8 | 204.9 | 207.3 | 182.5 | 202.0 | +1.8 |
| E2 | 쪼갬 t=2 n=3 | quic-go | North Europe | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 98.4 | 99.1 | 101.2 | 77.0 | 96.5 | +1.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Southeast Asia | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 244.6 | 246.9 | 249.1 | 223.1 | 242.5 | +2.1 |
| E2 | 쪼갬 t=2 n=3 | quic-go | West US 2 | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 86.0 | 86.7 | 88.1 | 64.6 | 84.0 | +2.0 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Canada Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.4 | 45.1 | 45.5 | 23.1 | 38.0 | +6.4 |
| E2 | 쪼갬 t=2 n=3 | quic-go | East US | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.9 | 45.8 | 46.7 | 23.4 | 38.0 | +6.9 |
| E2 | 쪼갬 t=2 n=3 | quic-go | France Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 114.5 | 116.7 | 118.8 | 93.2 | 109.0 | +5.5 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Germany West Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 123.5 | 125.3 | 126.4 | 102.3 | 117.0 | +6.5 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Japan East | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 186.3 | 188.1 | 189.5 | 164.9 | 180.5 | +5.8 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Korea Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 208.1 | 210.2 | 211.0 | 186.8 | 202.0 | +6.1 |
| E2 | 쪼갬 t=2 n=3 | quic-go | North Europe | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 103.2 | 104.3 | 105.8 | 81.8 | 96.5 | +6.7 |
| E2 | 쪼갬 t=2 n=3 | quic-go | Southeast Asia | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 249.0 | 251.5 | 252.1 | 227.7 | 242.5 | +6.5 |
| E2 | 쪼갬 t=2 n=3 | quic-go | West US 2 | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 90.9 | 92.3 | 93.7 | 69.4 | 84.0 | +6.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Canada Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 98.4 | 99.4 | 101.3 | 77.1 | 96.5 | +1.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | East US | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 96.9 | 98.7 | 72.6 | 92.0 | +2.0 |
| E2 | 쪼갬 t=2 n=5 | quic-go | France Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 43.2 | 45.7 | 47.0 | 20.7 | 39.5 | +3.7 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Germany West Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 50.3 | 52.6 | 55.0 | 27.7 | 46.5 | +3.8 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Japan East | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.4 | 52.6 | 54.5 | 30.0 | 49.5 | +1.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Korea Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.2 | 52.1 | 53.5 | 30.0 | 49.5 | +1.7 |
| E2 | 쪼갬 t=2 n=5 | quic-go | North Europe | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 43.2 | 45.4 | 46.7 | 20.7 | 39.5 | +3.7 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Southeast Asia | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 93.8 | 94.5 | 95.7 | 72.6 | 92.0 | +1.8 |
| E2 | 쪼갬 t=2 n=5 | quic-go | West US 2 | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 122.3 | 123.1 | 124.4 | 101.1 | 120.5 | +1.8 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Canada Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 103.5 | 104.7 | 105.3 | 82.1 | 96.5 | +7.0 |
| E2 | 쪼갬 t=2 n=5 | quic-go | East US | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 98.9 | 100.4 | 101.0 | 77.6 | 92.0 | +6.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | France Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 49.4 | 53.0 | 53.8 | 26.9 | 39.5 | +9.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Germany West Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.4 | 59.5 | 60.9 | 33.9 | 46.5 | +9.9 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Japan East | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.0 | 56.6 | 57.2 | 34.7 | 49.5 | +6.5 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Korea Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.2 | 57.2 | 58.2 | 35.0 | 49.5 | +6.7 |
| E2 | 쪼갬 t=2 n=5 | quic-go | North Europe | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 49.5 | 52.0 | 53.5 | 26.9 | 39.5 | +10.0 |
| E2 | 쪼갬 t=2 n=5 | quic-go | Southeast Asia | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 98.8 | 100.2 | 102.1 | 77.5 | 92.0 | +6.8 |
| E2 | 쪼갬 t=2 n=5 | quic-go | West US 2 | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 127.2 | 128.4 | 129.3 | 105.9 | 120.5 | +6.7 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Canada Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.8 | 40.5 | 40.7 | 18.6 | 38.0 | +1.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | East US | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 39.9 | 41.7 | 42.6 | 18.6 | 38.0 | +1.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | France Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 33.8 | 34.7 | 35.5 | 12.5 | 32.0 | +1.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Germany West Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 33.8 | 34.5 | 35.0 | 12.5 | 32.0 | +1.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Japan East | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.4 | 52.3 | 53.4 | 30.0 | 49.5 | +1.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Korea Central | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 51.4 | 52.6 | 54.8 | 30.0 | 49.5 | +1.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | North Europe | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 48.4 | 49.3 | 50.1 | 27.1 | 46.5 | +1.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Southeast Asia | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.6 | 95.9 | 72.5 | 92.0 | +2.0 |
| E2 | 쪼갬 t=2 n=7 | quic-go | West US 2 | frost-pre | 2 | fastest | 0 | 1 |  | 200 | 200 | 85.8 | 86.7 | 88.3 | 64.6 | 84.0 | +1.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Canada Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.7 | 45.5 | 46.5 | 23.4 | 38.0 | +6.7 |
| E2 | 쪼갬 t=2 n=7 | quic-go | East US | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 44.9 | 46.1 | 46.9 | 23.7 | 38.0 | +6.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | France Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 38.9 | 40.3 | 42.3 | 17.6 | 32.0 | +6.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Germany West Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 38.8 | 39.8 | 39.9 | 17.5 | 32.0 | +6.8 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Japan East | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.4 | 57.4 | 58.1 | 35.0 | 49.5 | +6.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Korea Central | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 56.4 | 58.4 | 60.2 | 35.0 | 49.5 | +6.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | North Europe | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 53.4 | 54.2 | 54.7 | 32.0 | 46.5 | +6.9 |
| E2 | 쪼갬 t=2 n=7 | quic-go | Southeast Asia | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 99.1 | 100.3 | 101.8 | 77.7 | 92.0 | +7.1 |
| E2 | 쪼갬 t=2 n=7 | quic-go | West US 2 | rsa | 2 | fastest | 0 | 1 |  | 200 | 200 | 91.0 | 92.8 | 93.6 | 69.7 | 84.0 | +7.0 |
| E2 | 쪼갬 t=3 | quic-go | Canada Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 86.0 | 86.7 | 88.1 | 64.6 | 84.0 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | East US | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 93.9 | 94.4 | 94.8 | 72.6 | 92.0 | +1.9 |
| E2 | 쪼갬 t=3 | quic-go | France Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 41.5 | 42.4 | 44.7 | 20.2 | 39.5 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | Germany West Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 48.4 | 49.2 | 50.3 | 27.1 | 46.5 | +1.9 |
| E2 | 쪼갬 t=3 | quic-go | Japan East | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.5 | 95.9 | 72.6 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | Korea Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 89.9 | 90.6 | 91.3 | 68.6 | 88.0 | +1.9 |
| E2 | 쪼갬 t=3 | quic-go | North Europe | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 48.5 | 49.1 | 49.4 | 27.1 | 46.5 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | Southeast Asia | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.2 | 95.0 | 96.2 | 72.7 | 92.0 | +2.2 |
| E2 | 쪼갬 t=3 | quic-go | West US 2 | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.6 | 95.6 | 72.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 | quic-go | Canada Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 91.0 | 92.3 | 93.7 | 69.7 | 84.0 | +7.0 |
| E2 | 쪼갬 t=3 | quic-go | East US | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 99.0 | 99.9 | 100.7 | 77.6 | 92.0 | +7.0 |
| E2 | 쪼갬 t=3 | quic-go | France Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 46.5 | 47.6 | 48.3 | 25.2 | 39.5 | +7.0 |
| E2 | 쪼갬 t=3 | quic-go | Germany West Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 53.4 | 54.6 | 55.3 | 32.1 | 46.5 | +6.9 |
| E2 | 쪼갬 t=3 | quic-go | Japan East | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 98.9 | 99.7 | 100.7 | 77.6 | 92.0 | +6.9 |
| E2 | 쪼갬 t=3 | quic-go | Korea Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.5 | 95.8 | 96.2 | 73.3 | 88.0 | +6.5 |
| E2 | 쪼갬 t=3 | quic-go | North Europe | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 53.3 | 54.1 | 55.9 | 32.0 | 46.5 | +6.8 |
| E2 | 쪼갬 t=3 | quic-go | Southeast Asia | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 99.3 | 100.3 | 101.0 | 77.8 | 92.0 | +7.3 |
| E2 | 쪼갬 t=3 | quic-go | West US 2 | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 99.0 | 99.9 | 100.7 | 77.6 | 92.0 | +7.0 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Canada Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 121.0 | 123.6 | 124.8 | 98.3 | 117.0 | +4.0 |
| E2 | 쪼갬 t=3 n=3 | quic-go | East US | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 116.1 | 117.8 | 118.9 | 94.6 | 114.0 | +2.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | France Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 43.4 | 45.7 | 47.3 | 20.8 | 39.5 | +3.9 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Germany West Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 49.6 | 52.1 | 53.7 | 27.5 | 46.5 | +3.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Japan East | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 259.3 | 262.0 | 262.9 | 236.7 | 255.5 | +3.8 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Korea Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 261.5 | 262.4 | 265.5 | 240.1 | 259.5 | +2.0 |
| E2 | 쪼갬 t=3 n=3 | quic-go | North Europe | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 48.6 | 49.3 | 50.0 | 27.1 | 46.5 | +2.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Southeast Asia | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 198.0 | 198.5 | 199.0 | 176.6 | 196.0 | +2.0 |
| E2 | 쪼갬 t=3 n=3 | quic-go | West US 2 | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 176.6 | 177.8 | 179.4 | 155.1 | 174.5 | +2.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Canada Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 126.1 | 129.7 | 131.0 | 103.8 | 117.0 | +9.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | East US | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 120.7 | 122.7 | 124.4 | 99.3 | 114.0 | +6.7 |
| E2 | 쪼갬 t=3 n=3 | quic-go | France Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 49.6 | 53.1 | 54.8 | 26.8 | 39.5 | +10.1 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Germany West Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 56.0 | 59.3 | 60.2 | 33.4 | 46.5 | +9.5 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Japan East | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 265.5 | 269.0 | 270.2 | 242.9 | 255.5 | +10.0 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Korea Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 266.4 | 268.0 | 269.8 | 245.0 | 259.5 | +6.9 |
| E2 | 쪼갬 t=3 n=3 | quic-go | North Europe | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 53.1 | 53.9 | 54.8 | 32.0 | 46.5 | +6.6 |
| E2 | 쪼갬 t=3 n=3 | quic-go | Southeast Asia | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 202.6 | 207.2 | 209.4 | 181.3 | 196.0 | +6.6 |
| E2 | 쪼갬 t=3 n=3 | quic-go | West US 2 | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 181.8 | 186.0 | 188.3 | 160.2 | 174.5 | +7.3 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Canada Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 86.2 | 88.5 | 90.1 | 64.7 | 84.0 | +2.2 |
| E2 | 쪼갬 t=3 n=5 | quic-go | East US | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.8 | 95.6 | 72.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 n=5 | quic-go | France Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 111.6 | 114.2 | 116.6 | 88.9 | 107.5 | +4.1 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Germany West Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 117.9 | 120.7 | 122.9 | 95.3 | 114.0 | +3.9 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Japan East | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 184.0 | 184.7 | 186.5 | 162.6 | 182.0 | +2.0 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Korea Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 206.5 | 207.5 | 208.7 | 185.2 | 204.5 | +2.0 |
| E2 | 쪼갬 t=3 n=5 | quic-go | North Europe | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.6 | 94.9 | 72.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Southeast Asia | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 188.6 | 189.4 | 190.6 | 167.2 | 186.5 | +2.1 |
| E2 | 쪼갬 t=3 n=5 | quic-go | West US 2 | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.2 | 97.1 | 98.5 | 72.7 | 92.0 | +2.2 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Canada Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 91.0 | 92.5 | 93.7 | 69.7 | 84.0 | +7.0 |
| E2 | 쪼갬 t=3 n=5 | quic-go | East US | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 98.8 | 100.2 | 101.1 | 77.6 | 92.0 | +6.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | France Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 123.3 | 127.3 | 129.1 | 100.6 | 107.5 | +15.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Germany West Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 130.1 | 134.3 | 135.8 | 107.6 | 114.0 | +16.1 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Japan East | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 188.8 | 189.7 | 191.6 | 167.4 | 182.0 | +6.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Korea Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 211.3 | 212.2 | 212.9 | 190.0 | 204.5 | +6.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | North Europe | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 104.8 | 110.8 | 112.5 | 83.0 | 92.0 | +12.8 |
| E2 | 쪼갬 t=3 n=5 | quic-go | Southeast Asia | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 193.7 | 198.3 | 199.5 | 172.2 | 186.5 | +7.2 |
| E2 | 쪼갬 t=3 n=5 | quic-go | West US 2 | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 99.2 | 104.0 | 106.8 | 77.7 | 92.0 | +7.2 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Canada Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 111.1 | 111.8 | 113.3 | 89.6 | 109.0 | +2.1 |
| E2 | 쪼갬 t=3 n=7 | quic-go | East US | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 109.6 | 110.4 | 110.9 | 88.2 | 107.5 | +2.1 |
| E2 | 쪼갬 t=3 n=7 | quic-go | France Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 41.5 | 42.5 | 44.0 | 20.2 | 39.5 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Germany West Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 48.6 | 49.2 | 49.9 | 27.2 | 46.5 | +2.1 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Japan East | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 95.0 | 96.3 | 72.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Korea Central | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 90.0 | 90.7 | 91.3 | 68.7 | 88.0 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | North Europe | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 48.5 | 49.4 | 51.7 | 27.1 | 46.5 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Southeast Asia | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.7 | 95.3 | 72.6 | 92.0 | +2.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | West US 2 | frost-pre | 3 | fastest | 0 | 1 |  | 200 | 200 | 146.1 | 146.9 | 149.1 | 124.7 | 144.0 | +2.1 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Canada Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 116.0 | 117.1 | 118.4 | 94.6 | 109.0 | +7.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | East US | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 114.5 | 115.4 | 117.2 | 93.1 | 107.5 | +7.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | France Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 46.4 | 47.7 | 49.2 | 25.2 | 39.5 | +6.9 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Germany West Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 53.4 | 54.6 | 56.4 | 32.1 | 46.5 | +6.9 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Japan East | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 99.0 | 100.4 | 101.6 | 77.7 | 92.0 | +7.0 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Korea Central | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 95.2 | 96.4 | 98.6 | 73.8 | 88.0 | +7.2 |
| E2 | 쪼갬 t=3 n=7 | quic-go | North Europe | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 53.6 | 54.9 | 56.0 | 32.2 | 46.5 | +7.1 |
| E2 | 쪼갬 t=3 n=7 | quic-go | Southeast Asia | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 98.9 | 99.7 | 101.0 | 77.6 | 92.0 | +6.9 |
| E2 | 쪼갬 t=3 n=7 | quic-go | West US 2 | rsa | 3 | fastest | 0 | 1 |  | 200 | 200 | 151.2 | 152.3 | 154.8 | 129.7 | 144.0 | +7.2 |
| E2 | 쪼갬 t=4 | quic-go | Canada Central | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 98.7 | 99.4 | 100.6 | 77.3 | 96.5 | +2.2 |
| E2 | 쪼갬 t=4 | quic-go | East US | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 94.2 | 95.3 | 97.1 | 72.8 | 92.0 | +2.2 |
| E2 | 쪼갬 t=4 | quic-go | France Central | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 109.5 | 110.2 | 110.8 | 88.2 | 107.5 | +2.0 |
| E2 | 쪼갬 t=4 | quic-go | Germany West Central | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 116.1 | 116.7 | 117.1 | 94.7 | 114.0 | +2.1 |
| E2 | 쪼갬 t=4 | quic-go | Japan East | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 122.6 | 123.2 | 123.9 | 101.2 | 120.5 | +2.1 |
| E2 | 쪼갬 t=4 | quic-go | Korea Central | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 146.1 | 147.0 | 148.4 | 124.7 | 144.0 | +2.1 |
| E2 | 쪼갬 t=4 | quic-go | North Europe | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 94.0 | 94.7 | 95.1 | 72.7 | 92.0 | +2.0 |
| E2 | 쪼갬 t=4 | quic-go | Southeast Asia | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 184.2 | 185.2 | 185.9 | 162.8 | 182.0 | +2.2 |
| E2 | 쪼갬 t=4 | quic-go | West US 2 | frost-pre | 4 | fastest | 0 | 1 |  | 200 | 200 | 122.7 | 123.5 | 124.5 | 101.3 | 120.5 | +2.2 |
| E2 | 쪼갬 t=4 | quic-go | Canada Central | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 103.3 | 104.5 | 106.4 | 82.1 | 96.5 | +6.8 |
| E2 | 쪼갬 t=4 | quic-go | East US | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 99.2 | 101.1 | 103.2 | 77.8 | 92.0 | +7.2 |
| E2 | 쪼갬 t=4 | quic-go | France Central | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 118.7 | 120.1 | 121.0 | 97.5 | 107.5 | +11.2 |
| E2 | 쪼갬 t=4 | quic-go | Germany West Central | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 125.4 | 126.4 | 127.1 | 104.1 | 114.0 | +11.4 |
| E2 | 쪼갬 t=4 | quic-go | Japan East | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 127.5 | 128.7 | 129.6 | 106.2 | 120.5 | +7.0 |
| E2 | 쪼갬 t=4 | quic-go | Korea Central | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 151.1 | 152.6 | 154.6 | 129.7 | 144.0 | +7.1 |
| E2 | 쪼갬 t=4 | quic-go | North Europe | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 103.4 | 104.5 | 104.8 | 82.1 | 92.0 | +11.4 |
| E2 | 쪼갬 t=4 | quic-go | Southeast Asia | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 189.2 | 190.5 | 190.8 | 167.7 | 182.0 | +7.2 |
| E2 | 쪼갬 t=4 | quic-go | West US 2 | rsa | 4 | fastest | 0 | 1 |  | 200 | 200 | 132.6 | 133.7 | 134.4 | 111.2 | 120.5 | +12.1 |
| E2 | 쪼갬 t=5 | quic-go | Canada Central | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 111.2 | 111.8 | 112.2 | 89.8 | 109.0 | +2.2 |
| E2 | 쪼갬 t=5 | quic-go | East US | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 109.7 | 110.3 | 111.3 | 88.3 | 107.5 | +2.2 |
| E2 | 쪼갬 t=5 | quic-go | France Central | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 110.8 | 111.9 | 113.6 | 89.7 | 109.0 | +1.8 |
| E2 | 쪼갬 t=5 | quic-go | Germany West Central | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 119.1 | 120.1 | 121.3 | 97.8 | 117.0 | +2.1 |
| E2 | 쪼갬 t=5 | quic-go | Japan East | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 182.5 | 183.4 | 184.5 | 161.3 | 180.5 | +2.0 |
| E2 | 쪼갬 t=5 | quic-go | Korea Central | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 204.3 | 205.1 | 206.3 | 182.9 | 202.0 | +2.3 |
| E2 | 쪼갬 t=5 | quic-go | North Europe | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 98.7 | 99.6 | 100.8 | 77.3 | 96.5 | +2.2 |
| E2 | 쪼갬 t=5 | quic-go | Southeast Asia | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 184.8 | 186.2 | 187.9 | 163.3 | 182.5 | +2.3 |
| E2 | 쪼갬 t=5 | quic-go | West US 2 | frost-pre | 5 | fastest | 0 | 1 |  | 200 | 200 | 146.3 | 146.9 | 148.2 | 124.9 | 144.0 | +2.3 |
| E2 | 쪼갬 t=5 | quic-go | Canada Central | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 121.0 | 122.4 | 124.4 | 99.7 | 109.0 | +12.0 |
| E2 | 쪼갬 t=5 | quic-go | East US | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 119.4 | 120.4 | 122.4 | 98.0 | 107.5 | +11.9 |
| E2 | 쪼갬 t=5 | quic-go | France Central | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 116.9 | 119.2 | 120.6 | 95.8 | 109.0 | +7.9 |
| E2 | 쪼갬 t=5 | quic-go | Germany West Central | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 125.4 | 126.8 | 127.2 | 104.2 | 117.0 | +8.4 |
| E2 | 쪼갬 t=5 | quic-go | Japan East | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 192.5 | 194.2 | 197.4 | 171.1 | 180.5 | +12.0 |
| E2 | 쪼갬 t=5 | quic-go | Korea Central | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 214.2 | 215.3 | 218.9 | 192.7 | 202.0 | +12.2 |
| E2 | 쪼갬 t=5 | quic-go | North Europe | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 103.8 | 105.1 | 106.0 | 82.5 | 96.5 | +7.3 |
| E2 | 쪼갬 t=5 | quic-go | Southeast Asia | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 194.7 | 196.2 | 198.5 | 173.1 | 182.5 | +12.2 |
| E2 | 쪼갬 t=5 | quic-go | West US 2 | rsa | 5 | fastest | 0 | 1 |  | 200 | 200 | 151.1 | 152.3 | 155.4 | 129.6 | 144.0 | +7.1 |
| E2 | 일반 서버 복사 2곳 | quic-go | Canada Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 97.9 | 98.4 | 98.6 |  | 96.5 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | East US | p256 |  |  | 0 | 1 |  | 200 | 200 | 93.4 | 93.8 | 93.9 |  | 92.0 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | France Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 40.9 | 41.4 | 42.2 |  | 39.5 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | Germany West Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 47.9 | 48.3 | 48.5 |  | 46.5 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | Japan East | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.3 | 21.8 | 22.2 |  | 20.0 | +1.3 |
| E2 | 일반 서버 복사 2곳 | quic-go | Korea Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 50.8 | 51.2 | 51.3 |  | 49.5 | +1.3 |
| E2 | 일반 서버 복사 2곳 | quic-go | North Europe | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.4 | 21.8 | 22.4 |  | 20.0 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | Southeast Asia | p256 |  |  | 0 | 1 |  | 200 | 200 | 93.4 | 93.8 | 93.9 |  | 92.0 | +1.4 |
| E2 | 일반 서버 복사 2곳 | quic-go | West US 2 | p256 |  |  | 0 | 1 |  | 200 | 200 | 121.9 | 122.3 | 122.6 |  | 120.5 | +1.4 |
| E2 | 일반 서버 복사 3곳 | quic-go | Canada Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.4 | 21.9 | 22.2 |  | 20.0 | +1.4 |
| E2 | 일반 서버 복사 3곳 | quic-go | East US | p256 |  |  | 0 | 1 |  | 200 | 200 | 39.3 | 39.7 | 40.1 |  | 38.0 | +1.3 |
| E2 | 일반 서버 복사 3곳 | quic-go | France Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.3 | 21.8 | 22.3 |  | 20.0 | +1.3 |
| E2 | 일반 서버 복사 3곳 | quic-go | Germany West Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 33.3 | 33.8 | 34.0 |  | 32.0 | +1.3 |
| E2 | 일반 서버 복사 3곳 | quic-go | Japan East | p256 |  |  | 0 | 1 |  | 200 | 200 | 50.8 | 51.4 | 52.3 |  | 49.5 | +1.3 |
| E2 | 일반 서버 복사 3곳 | quic-go | Korea Central | p256 |  |  | 0 | 1 |  | 200 | 200 | 21.3 | 21.8 | 22.0 |  | 20.0 | +1.3 |
| E2 | 일반 서버 복사 3곳 | quic-go | North Europe | p256 |  |  | 0 | 1 |  | 200 | 200 | 40.9 | 41.4 | 41.6 |  | 39.5 | +1.4 |
| E2 | 일반 서버 복사 3곳 | quic-go | Southeast Asia | p256 |  |  | 0 | 1 |  | 200 | 200 | 89.4 | 89.8 | 90.0 |  | 88.0 | +1.4 |
| E2 | 일반 서버 복사 3곳 | quic-go | West US 2 | p256 |  |  | 0 | 1 |  | 200 | 200 | 85.4 | 85.8 | 86.2 |  | 84.0 | +1.4 |
