#!/usr/bin/env python3
"""다지역 배치 실험의 측정 명령을 만든다. 기존 실행기를 그대로 부른다.

사용자 위치 하나, 구현체 하나, 구성 하나가 명령 하나다. 명령은 run.py나
run_sign.py handshake를 부른다. 측정 조건은 placement.py의 계산 모델에서
나온다. 조건마다 계산 예측값을 predictions.csv에 적는다.

구성과 실행기는 다음과 같다.

  plain       일반 서버. run.py. client 왕복을 L + d(i,K)로 준다.
  near        근처 서버 + 키 서버 한 대. run_sign.py, plain-ed25519와 plain-rsa.
  split       쪼갬. run_sign.py, frost(미리 계산)와 rsa. signer 9대.
  replicated  일반 서버를 k곳에 복사. run.py. client 왕복을 L + min d(i,k)로 준다.

실험마다 기본 구성이 있다.

  E1  plain, near, split(t=3), replicated(k=3)
  E2  plain, split(t=2~5), replicated(k=2,3). E1과 같은 방법에 t와 복사 곳 수를 바꾼다.
  E3  split의 frost만. 링크 손실 --losses, 여유 signer 0대(fastest)와 1대(hedge t+1)
  E4  plain, split. 동시 연결 --concs

--dry-run이면 실행하지 않고 명령만 출력한다. predictions.csv와 commands.sh는 쓴다.
결과 폴더 구조는 OUT/<실험>/<구성>/<구현체>/<사용자 위치>/(run<r>/)이고, 그 안에
실행기가 조건마다 폴더를 만든다.
"""

import argparse
import csv
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

HARNESS = Path(__file__).resolve().parent
sys.path.insert(0, str(HARNESS))

import placement  # noqa: E402
from run_sign import cell_name, parse_config  # noqa: E402

REPO = HARNESS.parent
DEFAULT_CSV = REPO / "data" / "geo" / "rtt_azure.csv"
# 기본 결과 폴더는 저장소 밖이다. 환경 변수 QTH_GEO_OUT으로 바꿀 수 있다.
DEFAULT_OUT = Path(os.environ.get("QTH_GEO_OUT", REPO.parent / "qth-geo-results"))
IMPLS = "quic-go,quiche,s2n-quic,aioquic"
SIGNERS = 9
# 서명 방식 이름은 결과 표에 그대로 나온다. run.py의 일반 서버는 P-256 인증서를 쓴다.
PLAIN_SCHEME = "p256"

# 실험별 기본값. 명령줄에서 바꿀 수 있다.
EXPERIMENTS = {
    "E1": dict(configs="plain,near,split,replicated", ts="3", replicas="3", locations="all", n=200, repeats=1,
               losses="0", spares="0", concs="1"),
    "E2": dict(configs="plain,split,replicated", ts="2,3,4,5", replicas="2,3", locations="all", n=200, repeats=1,
               losses="0", spares="0", concs="1"),
    "E3": dict(configs="split", ts="3", replicas="3", locations="Southeast Asia,Germany West Central", n=1000,
               repeats=5, losses="0,1,2", spares="0,1", concs="1"),
    "E4": dict(configs="plain,split", ts="3", replicas="3", locations="Southeast Asia,Germany West Central", n=200,
               repeats=1, losses="0", spares="0", concs="1,10,100"),
}


@dataclass
class Job:
    """실행기를 한 번 부르는 명령과, 그 명령이 만드는 조건마다의 예측값."""
    exp: str
    config: str
    impl: str
    location: str
    directory: Path
    argv: list[str]
    rows: list[dict] = field(default_factory=list)
    note: str = ""


def slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def g(value: float) -> str:
    """실행기에 넘기는 숫자. 92.0은 92로 쓴다."""
    return f"{value:g}"


def plain_cell(impl: str, rtt: float, conc: int) -> str:
    """run.py가 만드는 조건 폴더 이름. loss와 delay는 0이다."""
    return f"{impl}_rtt{rtt:g}_loss0_d0_c{conc}"


def expand_cpus(cpu_list: str, count: int) -> str:
    """signer가 CPU 목록보다 많으면 목록을 되풀이해 CPU를 나눠 쓰게 한다.

    run_sign.py는 signer i에게 목록의 i번째 항목을 준다. 같은 번호가 여러 번
    나와도 받아들인다. 그래서 8코어 장비에서도 signer 9대가 뜬다.
    """
    cpus = [c for c in cpu_list.split(",") if c]
    if not cpus:
        raise ValueError("signer CPU 목록이 비어 있다")
    return ",".join(cpus[i % len(cpus)] for i in range(count))


def pick_locations(model: placement.Model, spec: str) -> list[int]:
    if spec == "all":
        return list(range(model.n))
    return [model.index(v.strip()) for v in spec.split(",") if v.strip()]


def common_cpu_flags(args) -> list[str]:
    return ["--server-cpus", args.server_cpus, "--client-cpus", args.client_cpus]


def plain_job(args, model, exp, config, impl, i, rtt, concs, rep, directory, times, key_places, k):
    """run.py로 일반 서버를 띄운다. rtt는 client와 서버 사이 왕복이다."""
    argv = [
        args.python, "harness/run.py", "--out", str(directory), "--servers", impl, "--delays", "0",
        "--rtts", g(rtt), "--n", str(args.n), "--client", args.client, "--certs", str(args.out / "certs"),
        *common_cpu_flags(args),
    ]
    if concs != [1]:
        argv += ["--concs", ",".join(str(c) for c in concs)]
    job = Job(exp, config, impl, model.names[i], directory, argv)
    for conc in concs:
        job.rows.append(dict(
            exp=exp, cell=str((directory / plain_cell(impl, rtt, conc)).relative_to(args.out / exp)), config=config,
            impl=impl, location=model.names[i], scheme=PLAIN_SCHEME, t="", k=k, key_places=key_places, policy="",
            loss_pct=0, conc=conc, rep=rep, client_rtt_ms=rtt, signer_rtts_ms="", predicted_ms=times[i],
        ))
    return job


def signer_job(args, model, exp, config, impl, i, configs, policies, rtt_spec, losses, conc, rep, directory,
               predicted, key_places, t, n_signers):
    """run_sign.py handshake. configs는 (표시 이름, 설정 문자열, 정책 허용 여부) 목록이다."""
    n = effective_n(args, conc)
    argv = [
        args.python, "harness/run_sign.py", "handshake", "--out", str(directory),
        "--server", impl, "--client", args.client, "--n", str(n),
        "--configs", ",".join(token for _, token, _ in configs),
        "--policies", ",".join(policies), "--transports", "quic4",
        "--rtts", rtt_spec, "--client-rtt", g(model.l),
        "--keys", str(args.out / "keys"),
        "--signer-cpu-list", expand_cpus(args.signer_cpu_list, n_signers * args.signer_cpus),
        "--signer-cpus", str(args.signer_cpus), *common_cpu_flags(args),
    ]
    if losses != [0.0]:
        argv += ["--losses", ",".join(g(v) for v in losses)]
    if conc != 1:
        argv += ["--conc", str(conc)]
    job = Job(exp, config, impl, model.names[i], directory, argv)
    for scheme, token, hedge_ok in configs:
        parsed = parse_config(token)
        for policy in policies:
            # run_sign.py는 hedge 정책을 frost에만 적용한다.
            if policy.startswith("hedge") and not hedge_ok:
                continue
            for loss in losses:
                name = cell_name(parsed, policy, "quic4", rtt_spec, loss)
                job.rows.append(dict(
                    exp=exp, cell=str((directory / name).relative_to(args.out / exp)), config=config, impl=impl,
                    location=model.names[i], scheme=scheme, t=t, k="", key_places=key_places, policy=policy,
                    loss_pct=loss, conc=conc, rep=rep, client_rtt_ms=model.l, signer_rtts_ms=rtt_spec,
                    predicted_ms=predicted,
                ))
    return job


def effective_n(args, conc: int) -> int:
    """동시 연결이 많으면 파도가 몇 번은 돌도록 횟수를 늘린다(이전 단계의 10과 100 조건과 같다)."""
    return args.n if conc == 1 else max(args.n, min(50 * conc, 2000))


def build_plan(args) -> list[Job]:
    model = placement.Model(*placement.load_rtt(args.rtt_csv), l_ms=args.l, same_ms=args.same)
    defaults = EXPERIMENTS[args.experiment]
    pick = lambda name: getattr(args, name) if getattr(args, name) is not None else defaults[name]  # noqa: E731
    configs = pick("configs").split(",")
    ts = [int(v) for v in pick("ts").split(",")]
    replicas = [int(v) for v in pick("replicas").split(",")]
    locations = pick_locations(model, pick("locations"))
    losses = [float(v) for v in pick("losses").split(",")]
    spares = [int(v) for v in pick("spares").split(",")]
    concs = [int(v) for v in pick("concs").split(",")]
    args.n = pick("n")
    repeats = pick("repeats")
    key = model.best_key() if args.key is None else model.index(args.key)
    exp = args.experiment
    impls = args.impls.split(",")
    jobs: list[Job] = []

    for config in configs:
        if config not in ("plain", "near", "split", "replicated"):
            raise ValueError(f"알 수 없는 구성: {config}")
    for config in configs:
        # 구성마다 변하는 값: split은 t, replicated는 복사 곳 수.
        variants = ts if config == "split" else replicas if config == "replicated" else [None]
        for variant in variants:
            for impl in impls:
                for i in locations:
                    for rep in range(1, repeats + 1):
                        label = {"plain": "plain", "near": "near", "split": f"split_t{variant}",
                                 "replicated": f"replicated_k{variant}"}[config]
                        directory = args.out / exp / label / impl / slug(model.names[i])
                        if repeats > 1:
                            directory = directory / f"run{rep}"
                        if config == "plain":
                            times = model.plain(key)
                            jobs.append(plain_job(args, model, exp, config, impl, i, times[i], concs, rep, directory,
                                                  times, model.names[key], ""))
                        elif config == "replicated":
                            keys = model.best_replicas(variant)
                            times = model.replicate(keys)
                            jobs.append(plain_job(args, model, exp, config, impl, i, times[i], concs, rep, directory,
                                                  times, "+".join(model.names[k] for k in keys), variant))
                        elif config == "near":
                            d = model.distance(i, key)
                            for conc in concs:
                                dirc = directory / f"conc{conc}" if len(concs) > 1 else directory
                                jobs.append(signer_job(
                                    args, model, exp, config, impl, i,
                                    [("plain-ed25519", "plain-ed25519:1:1", False), ("plain-rsa", "plain-rsa:1:1", False)],
                                    ["fastest"], g(d), [0.0], conc, rep, dirc, model.near(key)[i],
                                    model.names[key], "", 1,
                                ))
                        else:
                            rtt_spec = "/".join(g(model.distance(i, j)) for j in range(SIGNERS))
                            predicted = model.split(variant)[i]
                            # E3는 frost만 쓴다. 여유 signer 수마다 정책이 다르다.
                            policies = ["fastest" if s == 0 else f"hedge{variant + s}" for s in spares]
                            kinds = [("frost-pre", f"frost:{variant}:{SIGNERS}:pre", True)]
                            if exp != "E3":
                                kinds.append(("rsa", f"rsa:{variant}:{SIGNERS}", False))
                                policies = ["fastest"]
                            for conc in concs:
                                dirc = directory / f"conc{conc}" if len(concs) > 1 else directory
                                jobs.append(signer_job(
                                    args, model, exp, config, impl, i, kinds, policies, rtt_spec, losses, conc, rep,
                                    dirc, predicted, f"{SIGNERS}곳", variant, SIGNERS,
                                ))
    # plain과 replicated는 conc 목록을 한 명령에 담으므로, concs가 여러 개여도 명령은 하나다.
    return jobs


FIELDS = ["exp", "cell", "config", "impl", "location", "scheme", "t", "k", "key_places", "policy", "loss_pct", "conc",
          "rep", "client_rtt_ms", "signer_rtts_ms", "predicted_ms"]


def write_files(args, jobs: list[Job]) -> tuple[Path, Path]:
    folder = args.out / args.experiment
    folder.mkdir(parents=True, exist_ok=True)
    predictions = folder / "predictions.csv"
    with predictions.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for job in jobs:
            for row in job.rows:
                writer.writerow({**row, "predicted_ms": f"{row['predicted_ms']:.3f}"})
    commands = folder / "commands.sh"
    lines = ["#!/usr/bin/env bash", "# geo_campaign.py가 만든 명령이다. 저장소 루트에서 실행한다.", "set -u"]
    for job in jobs:
        lines.append(f"# {job.config} {job.impl} {job.location}")
        lines.append(shlex.join(job.argv))
    commands.write_text("\n".join(lines) + "\n")
    return predictions, commands


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", choices=sorted(EXPERIMENTS), help="실험 번호")
    parser.add_argument("--rtt-csv", type=Path, default=DEFAULT_CSV, help="지역 간 왕복 시간 CSV")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="결과를 둘 폴더. 기본값은 저장소 밖이다")
    parser.add_argument("--locations", help="사용자 위치 목록(이름이나 번호, 쉼표로 구분) 또는 all")
    parser.add_argument("--impls", default=IMPLS, help="구현체 목록")
    parser.add_argument("--configs", help="plain, near, split, replicated 중에서 쉼표로 구분")
    parser.add_argument("--ts", help="쪼갬의 t 목록")
    parser.add_argument("--replicas", help="일반 서버를 복사할 곳 수 목록(대륙마다 하나씩)")
    parser.add_argument("--key", help="키 위치. 없으면 평균이 가장 작은 곳")
    parser.add_argument("--n", type=int, help="조건마다 측정할 연결 수")
    parser.add_argument("--repeats", type=int, help="같은 조건을 되풀이하는 횟수. 되풀이마다 폴더가 나뉜다")
    parser.add_argument("--losses", help="signer 링크 손실(%%) 목록")
    parser.add_argument("--spares", help="여유 signer 수 목록. 0은 fastest, s는 hedge(t+s)")
    parser.add_argument("--concs", help="동시 연결 수 목록")
    parser.add_argument("--l", type=float, default=placement.DEFAULT_L, help="사용자에서 가장 가까운 지역까지의 왕복(ms)")
    parser.add_argument("--same", type=float, default=placement.DEFAULT_SAME, help="같은 지역 signer까지의 왕복(ms)")
    parser.add_argument("--client", default="quic-go", help="client 구현체(run.py의 --client)")
    parser.add_argument("--server-cpus", default="4,5", help="서버(coordinator)에 줄 CPU")
    parser.add_argument("--client-cpus", default="6,7", help="client에 줄 CPU. 동시 연결이 많으면 늘린다")
    parser.add_argument("--signer-cpu-list", default="0,1,2,3",
                        help="signer에 줄 CPU 목록. signer보다 짧으면 되풀이해 CPU를 나눠 쓴다")
    parser.add_argument("--signer-cpus", type=int, default=1, help="signer 한 대가 쓰는 CPU 수")
    parser.add_argument("--python", default="python3", help="실행기를 부를 인터프리터")
    parser.add_argument("--dry-run", action="store_true", help="실행하지 않고 명령만 출력한다")
    args = parser.parse_args()
    args.out = args.out.resolve()

    jobs = build_plan(args)
    predictions, commands = write_files(args, jobs)
    for job in jobs:
        print(f"# {job.exp} {job.config} {job.impl} {job.location}")
        print(shlex.join(job.argv))
    cells = sum(len(job.rows) for job in jobs)
    print(f"# 명령 {len(jobs)}개, 조건 {cells}개. 예측값: {predictions}, 명령 모음: {commands}", file=sys.stderr)
    if args.dry_run:
        return

    failed = []
    for job in jobs:
        # 실행기가 끝난 조건(meta.json이 있는 폴더)은 건너뛰므로 다시 실행해도 된다.
        job.directory.mkdir(parents=True, exist_ok=True)
        if subprocess.run(job.argv, cwd=REPO).returncode:
            failed.append(job)
    for job in failed:
        print(f"실패: {job.config} {job.impl} {job.location}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
