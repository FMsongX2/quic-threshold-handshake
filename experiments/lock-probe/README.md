# signer의 lock 시험

FROST signer 하나를 thread 여러 개가 부를 때, lock을 거는 방식에 따라 초당 서명 수가 어떻게 달라지는지 보는 시험이다. 계획과 예측은 [docs/worklog.md](../../docs/worklog.md)의 2026-12-09에 있다. 저장소의 signer service는 아직 바꾸지 않았다.

## 파일

| 파일 | 내용 |
| --- | --- |
| `frost-fine-grained.patch` | `bytemare/frost`의 patch. 공유 hasher를 호출마다 만드는 hasher로 바꾸고, nonce 표를 짧은 lock으로 감싸고, `Sign`이 nonce를 lock 안에서 찾아 지운 뒤 계산하게 한다. |
| `setup.sh` | library를 `./frost`에 복사하고 patch를 적용한다. |
| `main.go` | 시험 program. worker마다 `Commit` 하나와 `Sign` 하나를 정해진 시간 동안 되풀이한다. |
| `probe-m5pro.csv` | 개발 장비(Apple M5 Pro, 성능 core 6개, macOS)에서 조건마다 2.5초씩 3번 측정한 값. |

## 조건

- `coarse`: library 호출마다 바깥 lock 하나를 쥔다. signer service의 지금 구조다.
- `fine`: 바깥 lock이 없다. library가 nonce 표만 잠근다.
- lock: `sync.Mutex`, test-and-set spinlock(`tas`), test-and-test-and-set spinlock(`ttas`), `ttas`에 exponential backoff를 더한 것(`backoff`).

조건마다 측정 전에 서명 하나를 끝까지 만들어 검증하고, 같은 commitment로 `Sign`을 16개 동시에 불러 하나만 성공하는지 확인한다.

## 실행

```sh
sh setup.sh
go run -race . -threads 4 -seconds 1          # race detector로 확인
go build -o bench . && ./bench -threads 1,2,4,6 -seconds 2.5 -repeats 3
```

## 한계

- 개발 장비의 값이다. macOS에서는 thread를 core에 고정하지 못한다. 판단에 쓸 값은 core를 고정할 수 있는 host에서 다시 측정한다.
- signer의 계산만 측정한다. 요청을 받는 network 경로와 coordinator는 들어 있지 않다.
- patch는 `Sign`이 commitment 검증에 실패하면 nonce를 다시 등록한다. 그 사이에 같은 commitment로 온 다른 요청은 "모르는 commitment"로 실패한다.
