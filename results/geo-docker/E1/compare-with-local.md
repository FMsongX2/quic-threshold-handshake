| 구성 | 구현체 | 사용자 위치 | 서명 방식 | 계산 (ms) | local 중앙값 (ms) | docker 중앙값 (ms) | 차이 docker - local (ms) | 성공 local / docker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 근처 서버 + 키 서버 | quic-go | Canada Central | plain-ed25519 | 22.0 | 24.2 | 23.8 | -0.40 | 200/200 / 200/200 |
| 근처 서버 + 키 서버 | quic-go | Canada Central | plain-rsa | 22.0 | 25.1 | 24.6 | -0.50 | 200/200 / 200/200 |
| 근처 서버 + 키 서버 | quic-go | Germany West Central | plain-ed25519 | 117.0 | 119.5 | 119.2 | -0.30 | 200/200 / 200/200 |
| 근처 서버 + 키 서버 | quic-go | Germany West Central | plain-rsa | 117.0 | 120.3 | 120.0 | -0.30 | 200/200 / 200/200 |
| 근처 서버 + 키 서버 | quic-go | Southeast Asia | plain-ed25519 | 242.5 | 245.0 | 244.5 | -0.50 | 200/200 / 200/200 |
| 근처 서버 + 키 서버 | quic-go | Southeast Asia | plain-rsa | 242.5 | 245.8 | 245.4 | -0.40 | 200/200 / 200/200 |
| 일반 서버 | quic-go | Canada Central | p256 | 20.0 | 21.7 | 21.5 | -0.20 | 200/200 / 200/200 |
| 일반 서버 | quic-go | Germany West Central | p256 | 117.0 | 118.9 | 118.7 | -0.20 | 200/200 / 200/200 |
| 일반 서버 | quic-go | Southeast Asia | p256 | 242.5 | 244.4 | 244.2 | -0.20 | 200/200 / 200/200 |
| 일반 서버 복사 3곳 | quic-go | Canada Central | p256 | 20.0 | 21.8 | 21.5 | -0.30 | 200/200 / 200/200 |
| 일반 서버 복사 3곳 | quic-go | Germany West Central | p256 | 32.0 | 33.8 | 33.5 | -0.30 | 200/200 / 200/200 |
| 일반 서버 복사 3곳 | quic-go | Southeast Asia | p256 | 88.0 | 90.0 | 89.7 | -0.30 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Canada Central | frost-pre | 84.0 | 86.3 | 86.1 | -0.20 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Canada Central | rsa | 84.0 | 91.1 | 90.8 | -0.30 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Germany West Central | frost-pre | 46.5 | 48.9 | 48.8 | -0.10 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Germany West Central | rsa | 46.5 | 53.7 | 53.3 | -0.40 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Southeast Asia | frost-pre | 92.0 | 94.4 | 94.3 | -0.10 | 200/200 / 200/200 |
| 쪼갬 t=3 | quic-go | Southeast Asia | rsa | 92.0 | 99.3 | 99.0 | -0.30 | 200/200 / 200/200 |

조건 18개. 차이의 평균 -0.29 ms, 가장 작은 -0.50 ms, 가장 큰 -0.10 ms. 차이가 1.5 ms를 넘는 조건은 0개다.
