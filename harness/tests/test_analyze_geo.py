"""analyze_geo.py의 단위 시험. 작은 가짜 결과 폴더를 만들어 읽는다."""

import csv
import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS / "tests"))

import analyze_geo  # noqa: E402
import geo_campaign  # noqa: E402
from test_geo_campaign import make_args  # noqa: E402


def write_cell(cell: Path, times: list[float], failures: int = 0, d_sign: float | None = None, gz: bool = False) -> None:
    """실행기가 만드는 파일을 흉내 낸다. 예열 연결 하나와 측정 연결 len(times)+failures개."""
    cell.mkdir(parents=True, exist_ok=True)
    (cell / "meta.json").write_text(json.dumps({"exit_code": 0}))
    records = [{"i": 0, "warmup": True, "ok": True, "t_hs_ms": 999.0}]
    records += [{"i": i + 1, "warmup": False, "ok": True, "t_hs_ms": t} for i, t in enumerate(times)]
    records += [{"i": 100 + i, "warmup": False, "ok": False, "t_hs_ms": 0.0} for i in range(failures)]
    text = "\n".join(json.dumps(r) for r in records) + "\n"
    if gz:
        (cell / "client.jsonl.gz").write_bytes(gzip.compress(text.encode()))
    else:
        (cell / "client.jsonl").write_text(text)
    if d_sign is not None:
        traces = [{"total_ns": int(d_sign * 1e6), "rounds": []} for _ in times]
        traces.append({"error": "timeout"})
        (cell / "server-trace.jsonl.gz").write_bytes(gzip.compress(("\n".join(json.dumps(t) for t in traces) + "\n").encode()))


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def make(self, experiment, offsets, failures=None, **kw):
        """offsets[(config, scheme)]는 예측값에 더하는 값이다. 계산 예측값에 맞춘 가짜 결과를 쓴다."""
        args = make_args(self.out, experiment, **kw)
        jobs = geo_campaign.build_plan(args)
        geo_campaign.write_files(args, jobs)
        for job in jobs:
            for row in job.rows:
                key = (row["config"], row["scheme"], row["policy"], row["loss_pct"], row["t"])
                offset = offsets(row) if callable(offsets) else offsets.get(key, offsets.get(key[:2], 0.0))
                if offset is None:
                    continue
                times = [row["predicted_ms"] + offset + (i - 5) * 0.1 for i in range(10)]
                d = None if row["config"] in ("plain", "replicated") else 1.0
                write_cell(args.out / experiment / row["cell"], times, d_sign=d, gz=row["config"] == "split")
        return self.out / experiment


class Rows(Fixture):
    def test_reads_cells_and_computes_columns(self):
        folder = self.make("E1", {("plain", "p256"): 1.0, ("near", "plain-ed25519"): 1.0, ("near", "plain-rsa"): 1.0,
                                  ("split", "frost-pre"): 2.0, ("split", "rsa"): 3.0, ("replicated", "p256"): 1.0},
                           locations="Southeast Asia,Canada Central")
        rows = analyze_geo.load_rows([folder])
        self.assertEqual(len(rows), 12)
        plain = next(r for r in rows if r["config"] == "plain" and r["location"] == "Southeast Asia")
        self.assertEqual(plain["n"], 10)
        self.assertEqual(plain["ok_count"], 10)
        self.assertAlmostEqual(plain["predicted"], 242.5)
        # 표본은 predicted + 1 + (i-5)*0.1, i = 0..9. 중앙값은 5번째(i=4)다.
        self.assertAlmostEqual(plain["p50"], 242.5 + 1.0 - 0.1, places=6)
        self.assertAlmostEqual(plain["diff"], 0.9, places=6)
        self.assertIsNone(plain["d_sign_p50"])
        split = next(r for r in rows if r["scheme"] == "frost-pre" and r["location"] == "Southeast Asia")
        self.assertAlmostEqual(split["d_sign_p50"], 1.0)  # 오류 추적은 뺀다
        self.assertAlmostEqual(split["p99"], split["predicted"] + 2.0 + 0.4, places=6)

    def test_failures_are_counted(self):
        folder = self.make("E1", {}, locations="East US", configs="plain")
        with (folder / "predictions.csv").open() as f:
            cell = folder / next(csv.DictReader(f))["cell"]
        write_cell(cell, [40.0, 41.0, 42.0], failures=2)
        row = analyze_geo.load_rows([folder])[0]
        self.assertEqual((row["n"], row["ok_count"]), (5, 3))
        self.assertAlmostEqual(row["p50"], 41.0)

    def test_missing_cell_is_not_measured(self):
        folder = self.make("E1", lambda row: None, locations="East US", configs="plain")
        row = analyze_geo.load_rows([folder])[0]
        self.assertEqual((row["n"], row["ok_count"]), (0, 0))
        self.assertIsNone(row["p50"])
        cells = analyze_geo.table_rows([row])[0]
        self.assertEqual(cells[analyze_geo.COLUMNS.index("연결 시간 중앙값(ms)")], "")
        self.assertEqual(cells[analyze_geo.COLUMNS.index("횟수")], "0")

    def test_repeats_are_pooled(self):
        folder = self.make("E3", {("split", "frost-pre", "fastest", 0.0, 3): 0.0, ("split", "frost-pre", "hedge4", 0.0, 3): 0.0},
                           locations="Southeast Asia", losses="0", repeats=2)
        rows = analyze_geo.load_rows([folder])
        self.assertEqual(len(rows), 2)  # 정책 두 가지
        self.assertTrue(all(r["n"] == 20 and r["cells"] == 2 for r in rows))

    def test_table_has_the_requested_columns(self):
        for name in ["구성", "구현체", "사용자 위치", "서명 방식", "t", "횟수", "성공 수", "연결 시간 중앙값(ms)",
                     "연결 시간 p95(ms)", "연결 시간 p99(ms)", "서명 지연 중앙값(ms)", "계산 예측값(ms)", "측정-예측(ms)"]:
            self.assertIn(name, analyze_geo.COLUMNS)


class Verdicts(Fixture):
    def e1(self, split_offset):
        return self.make("E1", {("plain", "p256"): 0.5, ("near", "plain-ed25519"): 0.5, ("near", "plain-rsa"): 0.5,
                                ("split", "frost-pre"): split_offset, ("split", "rsa"): split_offset,
                                ("replicated", "p256"): 0.5})

    def test_e1_holds_when_split_matches_the_model(self):
        folder = self.e1(1.0)
        rows = analyze_geo.load_rows([folder])
        groups = analyze_geo.summarize_groups(rows)
        plain = analyze_geo.pick(groups, config="plain")
        split = analyze_geo.pick(groups, label="쪼갬 t=3", scheme="frost-pre")
        self.assertAlmostEqual(plain["pred_mean"], 121.1, places=1)
        self.assertAlmostEqual(split["pred_mean"], 74.7, places=1)
        self.assertTrue(plain["complete"] and split["complete"])
        text = "\n".join(analyze_geo.judge_e1(groups, rows))
        self.assertIn("성립", text)
        self.assertNotIn("성립하지 않는다", text)
        self.assertIn("9/9", text)  # 계산값과 5 ms 안

    def test_e1_fails_when_split_is_slow(self):
        folder = self.e1(60.0)  # 쪼갬이 계산보다 60 ms 느리다
        rows = analyze_geo.load_rows([folder])
        text = "\n".join(analyze_geo.judge_e1(analyze_geo.summarize_groups(rows), rows))
        self.assertIn("성립하지 않는다", text)
        self.assertIn("철회", text)

    def test_e1_incomplete(self):
        folder = self.make("E1", lambda row: None if row["location"] == "Japan East" else 0.5)
        rows = analyze_geo.load_rows([folder])
        text = "\n".join(analyze_geo.judge_e1(analyze_geo.summarize_groups(rows), rows))
        self.assertIn("판정할 수 없다", text)

    def test_subset_of_locations_is_not_judged(self):
        folder = self.make("E1", lambda row: 0.5, locations="East US,Southeast Asia,Canada Central")
        rows = analyze_geo.load_rows([folder])
        groups = analyze_geo.summarize_groups(rows, total_locations=9)
        text = "\n".join(analyze_geo.judge_e1(groups, rows))
        self.assertIn("판정할 수 없다", text)
        self.assertIn("전체를 판정할 수 없다", text)

    def test_e2(self):
        folder = self.make("E2", lambda row: 0.5 if row["config"] != "split" else 1.0)
        rows = analyze_geo.load_rows([folder])
        text = "\n".join(analyze_geo.judge_e2(analyze_geo.summarize_groups(rows)))
        # 가짜 결과는 일반 서버에 0.5 ms, 쪼갬에 1 ms를 더했다. 계산상 차이 -1.9%가 -1.5%가 된다.
        self.assertIn("-1.5%", text)
        self.assertNotIn("성립하지 않는다", text)
        self.assertIn("모든 조건에서 성립", text)

    def test_e3(self):
        def offset(row):
            if row["policy"] == "fastest":
                return 5.0 * row["loss_pct"]
            return 1.0
        folder = self.make("E3", offset, locations="Southeast Asia", repeats=1)
        rows = analyze_geo.load_rows([folder])
        text = "\n".join(analyze_geo.judge_e3(rows))
        self.assertIn("손실 1%: 1/1곳에서 줄었다", text)
        self.assertIn("손실 2%: 1/1곳에서 줄었다", text)
        self.assertIn("모든 조건에서 성립", text)

    def test_e3_fails_when_spare_does_not_help(self):
        folder = self.make("E3", lambda row: 1.0, locations="Southeast Asia", repeats=1)
        rows = analyze_geo.load_rows([folder])
        text = "\n".join(analyze_geo.judge_e3(rows))
        self.assertIn("성립하지 않는다", text)


class Cli(Fixture):
    def test_cli_writes_table_and_report(self):
        folder = self.make("E1", {("plain", "p256"): 0.5, ("split", "frost-pre"): 1.0, ("split", "rsa"): 1.0}, locations="East US",
                           configs="plain,split")
        result = subprocess.run([sys.executable, str(HARNESS / "analyze_geo.py"), str(folder)], capture_output=True, text=True,
                                check=True)
        self.assertIn("# 다지역 배치 실험 결과", result.stdout)
        with (folder / "table.csv").open(newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], analyze_geo.COLUMNS)
        self.assertEqual(len(rows), 1 + 3)
        self.assertTrue((folder / "report.md").exists())

    def test_cli_rejects_folder_without_predictions(self):
        result = subprocess.run([sys.executable, str(HARNESS / "analyze_geo.py"), str(self.out)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
