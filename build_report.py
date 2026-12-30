"""Validate committed results and build the standalone offline results explorer."""
from collections import Counter
import csv
import json
from pathlib import Path

from badge_study import summarise
from pilot import REVISION, SEED

HOME = Path(__file__).resolve().parent
DATA = HOME / "research"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(pilot, study, annotations):
    images = pilot["images"]
    lookup = {r["row"]: r for r in images}
    require(pilot["seed"] == SEED and pilot["dataset_revision"] == REVISION, "Dataset mismatch")
    require(len(images) == len(lookup) == 392, "Wrong sample size or duplicate rows")
    require(Counter(r["target"] for r in images) == Counter({i: 2 for i in range(196)}),
            "Need two photos per label")
    require(len(pilot["labels"]) == 196, "Incorrect label count")
    require(pilot["revision"] == study["revision"] and pilot["model"] == study["model"],
            "Different model sources")
    for k in (1, 3):
        require(pilot[f"correct_at_{k}"] == sum(r["rank"] <= k for r in images), "Bad accuracy")
    subset = study["images"]
    require([r["row"] for r in subset] == annotations and len(set(annotations)) == len(subset) == 24,
            "Missing or repeated annotation")
    require(study["summary"] == summarise(subset), "Invalid study summary")

    def check(item, target):
        top = item["top3"]
        require(len(set(top)) == len(top) == 3 and all(str(i) in pilot["labels"] for i in top),
                "Invalid candidates")
        require(0 <= item["score"] <= 1 and 1 <= item["rank"] <= 196, "Invalid prediction")
        require((item["rank"] == top.index(target)+1) if target in top else item["rank"] > 3,
                "Inconsistent rank")

    for row in images:
        check(row, row["target"])
    for row in subset:
        src = lookup[row["row"]]
        require(row["target"] == src["target"] and row["original"]["rank"] == src["rank"],
                "Badge study image mismatch")
        for mode in ("original", "badge", "control"):
            check(row[mode], row["target"])


def generate():
    data = json.loads((DATA / "pilot.json").read_text(encoding="utf-8"))
    badges = json.loads((DATA / "badge.json").read_text(encoding="utf-8"))
    with (DATA / "masks.csv").open(newline="") as f:
        verify(data, badges, [row["row"] for row in csv.DictReader(f)])
    data["badges"] = badges
    source = (DATA / "explorer.template").read_text(encoding="utf-8")
    return source.replace("__RESULTS__", json.dumps(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    (HOME / "static" / "results.html").write_text(generate(), encoding="utf-8")
