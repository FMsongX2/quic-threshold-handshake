# lock 시험

FROST signer 하나를 thread 여러 개가 부를 때, lock을 거는 범위와 lock의 종류에 따라 초당 서명 수가 어떻게 달라지는지 보는 시험이다. signer의 nonce 표만 떼어 낸 시험과 coordinator의 합치는 계산만 되풀이하는 시험이 함께 있다. 계획과 예측은 [docs/worklog.md](../../docs/worklog.md)의 2026-12-09에, 결과와 판정은 [docs/results-phase4-locks.md](../../docs/results-phase4-locks.md)에 있다.

## 파일

| 파일 | 내용 |
| --- | --- |
| `frost-fine-grained.patch` | `bytemare/frost`의 patch. 공유 hasher를 호출마다 만드는 hasher로 바꾸고, nonce 표를 짧은 lock으로 감싸고, `Sign`이 nonce를 lock 안에서 찾아 지운 뒤 계산하게 한다. `harness/forks/frost`가 이 patch를 적용한 복사본이다. |
| `setup.sh` | library를 `./frost`에 복사하고 patch를 적용한다. |
| `main.go`, `locks.go`, `signer.go`, `table.go` | 시험 program `bench`. 한 번 실행에 조건 하나를 측정해 CSV 한 줄을 낸다. |
| `run.py` | 조건들을 `taskset`으로 core에 고정해 순서를 섞어 되풀이하고 CSV에 모은다. |
| `analyze.py` | CSV를 조건별 평균, 95% 신뢰구간, thread 1개 대비 비로 요약한다. |
| `results-16core/` | AMD Ryzen 9 9950X3D(16 core)에서 조건마다 다섯 번 측정한 값과 요약(`summary.csv`). |
| `probe-m5pro.csv` | 개발 장비(Apple M5 Pro, 성능 core 6개, macOS)에서 처음 돌려 본 값. 이때의 `backoff`는 잠드는 방식이었다. |

## 조건

`bench signer`: worker마다 `Commit` 하나와 `Sign` 하나를 되풀이한다.

- `coarse`: library 호출마다 바깥 lock 하나를 쥔다. signer service의 `-frost-lock coarse`와 같은 구조다.
- `fine`: 바깥 lock이 없다. library가 nonce 표만 잠근다.
- `fine-cow`: `fine`에 더해 library가 `LambdaRegistry`를 read lock 없이 snapshot으로 읽는다.
- lock: `sync.Mutex`(`mutex`), test-and-set spinlock(`tas`), test-and-test-and-set spinlock(`ttas`), `ttas`에 exponential backoff를 더한 것(`backoff`). backoff는 잠들지 않고 임의의 횟수(상한 1~1,024, 실패마다 두 배)만큼 빈 반복을 돈다. Go에는 부를 수 있는 `pause` 명령이 없어서, 빈 반복은 아무도 쓰지 않는 변수를 읽는다.

조건마다 측정 전에 서명 하나를 끝까지 만들어 검증하고, 같은 commitment로 `Sign`을 16개 동시에 불러 하나만 성공하는지 확인한다.

`bench table`: nonce 표의 두 연산(등록, 찾아서 지우기)을 되풀이한다. 두 연산 사이에 `-work-ns`만큼 공유하지 않는 일(빈 반복)을 넣을 수 있다.

- `single`: map 하나에 lock 하나. patch한 library의 구조다.
- `striped`: map 64개에 lock 64개. lock마다 cache line을 따로 쓴다.
- `striped-packed`: `striped`와 같되 lock 64개가 memory에 붙어 있다.
- `syncmap`: `sync.Map`. 찾아서 지우기는 `LoadAndDelete` 하나다.

`bench aggregate`: coordinator가 signature share를 합치는 호출을 되풀이한다. `coarse`는 lock 하나 아래에서, `fine`은 lock 없이 부른다.

## 실행

```sh
sh setup.sh
go run -race . signer -mode fine -threads 4 -seconds 1        # race detector로 확인
go build -o bench .
python3 run.py signer --bench ./bench --out signer.csv        # table, work, aggregate, gc, share도 같다
python3 analyze.py signer.csv
```

`results-16core`의 값은 `--seconds`를 signer, gc, share에 3, table, work, aggregate에 2로 주고 `--repeats 5`로 측정했다. `bench`는 Go 1.27.2로 linux/amd64용으로 만들었다. signer, table, work의 자료에는 runtime이 알려 주는 값(`gc_paused`, `gc_cpus`, `idle_cpus`)과 `quorum`, `competitors` 열이 없다. 그 열은 뒤에 더했다.

## 한계

- library 호출만 측정한다. 요청을 받는 network 경로는 들어 있지 않다. service로 측정한 값은 결과 문서에 있다.
- 측정 host를 다른 사용자와 함께 썼다. 다른 process 하나가 CPU 하나를 계속 썼고 core에 고정되어 있지 않았다. thread 12개와 16개 조건은 그 process와 core를 나눠 썼다.
- patch는 `Sign`이 commitment 검증에 실패하면 nonce를 다시 등록한다. 그 사이에 같은 commitment로 온 다른 요청은 "모르는 commitment"로 실패한다.
