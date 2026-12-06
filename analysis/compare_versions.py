"""Calculate the change in arm-level error on identical clinical observations."""
import csv
from pathlib import Path
from statistics import mean
from math import sqrt

ROOT = Path(__file__).resolve().parents[1]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def main():
    historical = read_csv(ROOT / "input" / "v7_matched_predictions.csv")
    current = [r for r in read_csv(ROOT / "output" / "benchmark.csv") if r["role"] == "benchmark"]
    current_by_id = {row["id"]: row for row in current}
    assert len(historical) == len(current) == len(current_by_id) == 14
    assert {r["id"] for r in historical} == current_by_id.keys()
    for old in historical:
        assert float(old["observed"]) == float(current_by_id[old["id"]]["observed"])
    for version, rows, prediction in [("v7", historical, "v7_predicted"), ("v8", current, "predicted")]:
        errors = [float(row[prediction]) - float(row["observed"]) for row in rows]
        print(f"{version}: n={len(rows)}, RMSE={sqrt(mean(e ** 2 for e in errors)):.5f}, bias={mean(errors):.5f} mmHg")


if __name__ == "__main__":
    main()
