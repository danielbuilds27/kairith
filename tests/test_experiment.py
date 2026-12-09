from bench.generate import main as generate
from eval.run_experiment import main as experiment


def test_bench_and_experiment_run_end_to_end_offline(tmp_path):
    bench = generate(["--dry-run", "--scale", "0.15", "--out", str(tmp_path / "bench")])
    again = generate(["--dry-run", "--scale", "0.15", "--out", str(tmp_path / "bench2")])
    assert (bench / "events.jsonl").read_text() == (again / "events.jsonl").read_text()   # același seed, aceleași date
    out = experiment([str(bench), "--out", str(tmp_path / "results")])
    report = (out / "report.md").read_text()
    assert all(m in report for m in ("B1 gard cuvinte-cheie", "B2 per sesiune", "Kairith"))
