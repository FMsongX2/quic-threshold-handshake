# E1

복사한 파일 580개, 3.1 MB.

연결 기록과 서명 기록(`*.jsonl.gz`, 2.8 MB)을 함께 넣었다.

`--runner docker`로 측정한 E1이다. 분석은 [docs/results-geo-docker.md](../../../docs/results-geo-docker.md)에 있다.

- `compare-local.md`: local 측정(`results/geo/E1`)과 조건별로 맞댄 표. `harness/compare_geo.py`가 만든다.
- `host-load.csv`: 측정과 무관한 프로세스 두 개의 CPU 사용을 10초마다 적은 것. 열은 시각, 1분 load average, 가상 머신의 CPU 사용(코어), 응용 프로그램의 CPU 사용(코어)이다.
- `campaign-log.jsonl`의 `top_process`는 프로세스 이름 대신 종류(`vm`, `app`)로 적었다.
- `report.md`의 결과 폴더 경로는 줄여 적었다.
