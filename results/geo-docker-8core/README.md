# Docker로 측정한 다지역 배치 실험 (코어 8개 장비)

`--runner docker`로 측정한 E1, E2, E3, E5다. 분석은 [docs/results-geo-docker.md](../../docs/results-geo-docker.md)에 있다. `results/geo`(local 측정)와 장비가 다르고 지연을 넣는 방법이 다르다. `results/geo-docker`는 local 측정과 같은 장비에서 측정한 것이어서 따로 둔다.

| 폴더 | 범위 | 조건 |
| --- | --- | --- |
| `E1` | 구현체 4개, 사용자 위치 9곳 | 216 |
| `E2` | quic-go, 사용자 위치 9곳 | 207 |
| `E3` | quic-go, 사용자 위치 2곳, 1,000회씩 5번 | 60 |
| `E5` | quic-go, 사용자 위치 2곳 | 12 |

실험 폴더의 파일은 `results/geo`와 같다. 더 있는 것은 다음과 같다.

- `E*/compare-local.md`: local 측정과 조건별로 맞댄 표(연결 시간 중앙값). `E3/compare-local-p99.md`는 99번째 백분위수다. `harness/compare_geo.py`가 만든다.
- `E1/host-load.csv`, `host-load-before-restart.csv`, `host-load.csv`: 측정과 무관한 프로세스 두 개의 CPU 사용을 10초마다 적은 것이다. 열은 시각, 1분 load average, CPU 온도(°C, 마지막 파일에만 있다), 가상 머신의 CPU 사용(코어), 응용 프로그램의 CPU 사용(코어)이다. 가운데 파일은 E5와 E3의 첫 10개 조건, 마지막 파일은 E3의 나머지와 E2다.
- `campaign-log.jsonl`의 `top_process`는 프로세스 이름 대신 종류(`vm`, `app`, `other`)로 적었다.
- E1의 `report.md`에 있는 결과 폴더 경로는 줄여 적었다.
