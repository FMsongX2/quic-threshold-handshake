#!/usr/bin/env python3
"""같은 실험을 두 번 측정한 결과 표(analyze_geo.py의 table.csv)를 조건별로 맞대어 본다.

실행기나 장비를 바꿔 다시 측정했을 때 쓴다. 조건은 실험, 구성, 구현체, 사용자 위치, 서명 방식,
t, 정책, 손실, 동시 연결, 구간이 모두 같은 줄이다. 한쪽에만 있는 조건과 횟수가 0인 조건은 뺀다.

출력은 Markdown이다. 구성·서명 방식·구현체마다 연결 시간의 차이(둘째 - 첫째)를 모으고,
차이의 절댓값이 --tolerance(ms) 이하인 조건의 비율을 적는다. 기본은 중앙값이고 --column p99로 바꾼다.

compare_envs.py는 조건마다 한 줄씩 나란히 놓는다. 이 도구는 t, 손실, 구간까지 맞추므로 E2, E3, E5에도 쓴다.

    python3 harness/compare_geo.py results/geo/E1/table.csv results/geo-docker-8core/E1/table.csv --names local docker
"""

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

KEY = ("실험", "구성", "구현체", "사용자 위치", "서명 방식", "t", "정책", "손실(%)", "동시 연결", "구간")
GROUP = ("실험", "구성", "서명 방식", "구현체")
COLUMNS = {"median": "연결 시간 중앙값(ms)", "p99": "연결 시간 p99(ms)"}
SIGN = "서명 지연 중앙값(ms)"


def read_table(path: Path) -> dict[tuple, dict]:
    with path.open(newline="") as f:
        return {tuple(row[k] for k in KEY): row for row in csv.DictReader(f) if int(row["횟수"] or 0) > 0}


def number(text: str) -> float | None:
    return float(text) if text else None


def compare(first: dict[tuple, dict], second: dict[tuple, dict], column: str = COLUMNS["median"]) -> list[dict]:
    """두 표에 모두 있는 조건마다 column 값의 차이를 구한다. 한쪽에 값이 없는 조건은 뺀다."""
    pairs = []
    for key in sorted(first.keys() & second.keys()):
        a, b = first[key], second[key]
        if not a[column] or not b[column]:
            continue
        sign_a, sign_b = number(a[SIGN]), number(b[SIGN])
        pairs.append({
            **dict(zip(KEY, key)),
            "diff": float(b[column]) - float(a[column]),
            "sign_diff": sign_b - sign_a if sign_a is not None and sign_b is not None else None,
        })
    return pairs


def signed(value: float) -> str:
    return f"{value:+.1f}"


def report(pairs: list[dict], names: tuple[str, str], tolerance: float, only: int, column: str) -> str:
    groups = defaultdict(list)
    for pair in pairs:
        groups[tuple(pair[k] for k in GROUP)].append(pair)
    lines = [
        f"{column}의 차이({names[1]} - {names[0]}, ms). 조건 {len(pairs)}개를 맞대었고 "
        f"한쪽에만 있는 조건은 {only}개다.",
        "",
        "| 실험 | 구성 | 서명 방식 | 구현체 | 조건 수 | 차이의 평균 | 차이의 최솟값 | 차이의 최댓값 "
        f"| {tolerance:g} ms 안 | 서명 지연 차이의 평균 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key in sorted(groups):
        diffs = [p["diff"] for p in groups[key]]
        sign_diffs = [p["sign_diff"] for p in groups[key] if p["sign_diff"] is not None]
        inside = sum(abs(d) <= tolerance for d in diffs)
        lines.append("| " + " | ".join([
            *key, str(len(diffs)), signed(statistics.mean(diffs)), signed(min(diffs)), signed(max(diffs)),
            f"{inside}/{len(diffs)}", signed(statistics.mean(sign_diffs)) if sign_diffs else "",
        ]) + " |")
    inside = sum(abs(p["diff"]) <= tolerance for p in pairs)
    share = 100 * inside / len(pairs) if pairs else 0.0
    lines += ["", f"차이가 {tolerance:g} ms 안인 조건은 {inside}/{len(pairs)}개({share:.1f}%)다."]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("first", type=Path, help="기준 표(table.csv)")
    parser.add_argument("second", type=Path, help="비교할 표(table.csv)")
    parser.add_argument("--names", nargs=2, default=("first", "second"), help="두 표의 이름")
    parser.add_argument("--tolerance", type=float, default=3.0, help="같다고 볼 차이(ms)")
    parser.add_argument("--column", choices=sorted(COLUMNS), default="median", help="맞대어 볼 값")
    parser.add_argument("--out", type=Path, help="Markdown을 쓸 파일. 없으면 출력만 한다")
    args = parser.parse_args()
    first, second = read_table(args.first), read_table(args.second)
    column = COLUMNS[args.column]
    text = report(compare(first, second, column), tuple(args.names), args.tolerance,
                  len(first.keys() ^ second.keys()), column)
    print(text)
    if args.out:
        args.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
