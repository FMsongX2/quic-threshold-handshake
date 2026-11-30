"""geo_campaign.py의 단위 시험. Docker 없이 명령과 예측값만 확인한다."""

import csv
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HARNESS))

import geo_campaign  # noqa: E402
import placement  # noqa: E402


def make_args(out: Path, experiment="E1", **overrides) -> Namespace:
    values = dict(
        experiment=experiment, rtt_csv=geo_campaign.DEFAULT_CSV, out=out, locations=None, impls="quic-go", configs=None,
        ts=None, replicas=None, key=None, n=None, repeats=None, losses=None, spares=None, concs=None, l=20.0, same=2.0,
        client="quic-go", server_cpus="4,5", client_cpus="6,7", signer_cpu_list="0,1,2,3", signer_cpus=1,
        python="python3", dry_run=True,
    )
    values.update(overrides)
    return Namespace(**values)


def option(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


class Plan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def jobs(self, experiment="E1", **kw):
        return geo_campaign.build_plan(make_args(self.out, experiment, **kw))

    def find(self, jobs, config, location):
        return next(j for j in jobs if j.config == config and j.location == location)

    def test_e1_counts(self):
        jobs = self.jobs(impls="quic-go,quiche,s2n-quic,aioquic")
        # 구성 4가지 x 사용자 위치 9곳 x 구현체 4개
        self.assertEqual(len(jobs), 4 * 9 * 4)
        # 조건 수: plain 1, near 2(ed25519, rsa), split 2(frost, rsa), replicated 1
        self.assertEqual(sum(len(j.rows) for j in jobs), (1 + 2 + 2 + 1) * 9 * 4)

    def test_plain_uses_run_py_with_l_plus_distance(self):
        job = self.find(self.jobs(), "plain", "Southeast Asia")
        self.assertIn("harness/run.py", job.argv)
        self.assertEqual(option(job.argv, "--rtts"), "242.5")
        self.assertEqual(option(job.argv, "--delays"), "0")
        self.assertEqual(option(job.argv, "--servers"), "quic-go")
        self.assertEqual(job.rows[0]["predicted_ms"], 242.5)

    def test_plain_at_key_region_is_l(self):
        job = self.find(self.jobs(), "plain", "Canada Central")
        self.assertEqual(option(job.argv, "--rtts"), "20")

    def test_near_uses_run_sign_with_key_distance(self):
        jobs = self.jobs()
        far = self.find(jobs, "near", "Southeast Asia")
        self.assertIn("harness/run_sign.py", far.argv)
        self.assertEqual(option(far.argv, "--configs"), "plain-ed25519:1:1,plain-rsa:1:1")
        self.assertEqual(option(far.argv, "--rtts"), "222.5")
        self.assertEqual(option(far.argv, "--client-rtt"), "20")
        self.assertEqual(far.rows[0]["predicted_ms"], 242.5)
        home = self.find(jobs, "near", "Canada Central")
        self.assertEqual(option(home.argv, "--rtts"), "2")
        self.assertEqual(home.rows[0]["predicted_ms"], 22.0)

    def test_split_lists_nine_signer_rtts(self):
        job = self.find(self.jobs(), "split", "Germany West Central")
        spec = option(job.argv, "--rtts")
        values = [float(v) for v in spec.split("/")]
        self.assertEqual(len(values), 9)
        self.assertEqual(values[4], 2.0)  # 같은 지역 signer
        self.assertEqual(option(job.argv, "--configs"), "frost:3:9:pre,rsa:3:9")
        self.assertEqual(option(job.argv, "--policies"), "fastest")
        self.assertEqual(option(job.argv, "--transports"), "quic4")
        self.assertEqual(option(job.argv, "--client-rtt"), "20")
        self.assertEqual(job.rows[0]["predicted_ms"], 46.5)

    def test_replicated_k3(self):
        job = self.find(self.jobs(), "replicated", "Southeast Asia")
        self.assertEqual(option(job.argv, "--rtts"), "88")
        self.assertEqual(job.rows[0]["key_places"], "Canada Central+France Central+Korea Central")

    def test_signer_cpus_are_shared_on_small_hosts(self):
        job = self.find(self.jobs(), "split", "East US")
        self.assertEqual(option(job.argv, "--signer-cpu-list"), "0,1,2,3,0,1,2,3,0")
        self.assertEqual(geo_campaign.expand_cpus("0,1,2,3,8,10,11,12,13", 9), "0,1,2,3,8,10,11,12,13")
        self.assertEqual(geo_campaign.expand_cpus("5", 3), "5,5,5")
        with self.assertRaises(ValueError):
            geo_campaign.expand_cpus("", 3)

    def test_cell_names_match_the_runner(self):
        from run_sign import cell_name, parse_config
        job = self.find(self.jobs(), "split", "East US")
        frost = next(r for r in job.rows if r["scheme"] == "frost-pre")
        spec = option(job.argv, "--rtts")
        expected = cell_name(parse_config("frost:3:9:pre"), "fastest", "quic4", spec, 0.0)
        self.assertEqual(Path(frost["cell"]).name, expected)
        plain = self.find(self.jobs(), "plain", "East US").rows[0]
        self.assertEqual(Path(plain["cell"]).name, "quic-go_rtt38_loss0_d0_c1")

    def test_e2_sweeps_t_and_copies(self):
        jobs = self.jobs("E2", locations="East US")
        splits = sorted(option(j.argv, "--configs") for j in jobs if j.config == "split")
        self.assertEqual(splits, ["frost:2:9:pre,rsa:2:9", "frost:3:9:pre,rsa:3:9", "frost:4:9:pre,rsa:4:9",
                                  "frost:5:9:pre,rsa:5:9"])
        copies = sorted(option(j.argv, "--rtts") for j in jobs if j.config == "replicated")
        self.assertEqual(len(copies), 2)

    def test_e3_losses_and_spare_signer(self):
        jobs = self.jobs("E3", repeats=1)
        job = self.find(jobs, "split", "Southeast Asia")
        self.assertEqual(option(job.argv, "--configs"), "frost:3:9:pre")
        self.assertEqual(option(job.argv, "--policies"), "fastest,hedge4")
        self.assertEqual(option(job.argv, "--losses"), "0,1,2")
        self.assertEqual(option(job.argv, "--n"), "1000")
        self.assertEqual(len(job.rows), 2 * 3)
        self.assertEqual({r["policy"] for r in job.rows}, {"fastest", "hedge4"})
        self.assertEqual({r["loss_pct"] for r in job.rows}, {0.0, 1.0, 2.0})

    def test_e3_repeats_use_separate_folders(self):
        jobs = self.jobs("E3", locations="Southeast Asia")
        self.assertEqual(len(jobs), 5)
        self.assertEqual(sorted(j.directory.name for j in jobs), [f"run{r}" for r in range(1, 6)])

    def test_e4_concurrency(self):
        jobs = self.jobs("E4", locations="Southeast Asia")
        split = [j for j in jobs if j.config == "split"]
        self.assertEqual(sorted(option(j.argv, "--conc") if "--conc" in j.argv else "1" for j in split), ["1", "10", "100"])
        big = next(j for j in split if "--conc" in j.argv and option(j.argv, "--conc") == "100")
        self.assertEqual(option(big.argv, "--n"), "2000")
        plain = next(j for j in jobs if j.config == "plain")
        self.assertEqual(option(plain.argv, "--concs"), "1,10,100")
        self.assertEqual(len(plain.rows), 3)

    def test_unknown_location_and_config(self):
        with self.assertRaises(KeyError):
            self.jobs(locations="Atlantis")
        with self.assertRaises(ValueError):
            self.jobs(configs="magic")

    def test_prediction_matches_placement(self):
        model = placement.Model(*placement.load_rtt(geo_campaign.DEFAULT_CSV))
        for job in self.jobs():
            if job.config == "split":
                self.assertAlmostEqual(job.rows[0]["predicted_ms"], model.split(3)[model.index(job.location)])


class Cli(unittest.TestCase):
    def test_dry_run_prints_commands_and_writes_predictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(HARNESS / "geo_campaign.py"), "E1", "--dry-run", "--out", tmp, "--impls", "quic-go",
                 "--locations", "Japan East"],
                capture_output=True, text=True, check=True,
            )
            lines = [l for l in result.stdout.splitlines() if not l.startswith("#")]
            self.assertEqual(len(lines), 4)
            self.assertTrue(all(l.startswith("python3 harness/run") for l in lines))
            with (Path(tmp) / "E1" / "predictions.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 6)
            self.assertEqual({r["location"] for r in rows}, {"Japan East"})
            self.assertTrue((Path(tmp) / "E1" / "commands.sh").exists())


if __name__ == "__main__":
    unittest.main()
