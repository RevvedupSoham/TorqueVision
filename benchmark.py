"""Run a paired badge vs control experiment on labelled images."""
import csv
import sys
from pathlib import Path
from PIL import Image, ImageOps
from app import compare, model


def rectangle(text, width, height):
    x, y, u, v = map(int, text.split(","))
    if not (0 <= x < u <= width and 0 <= y < v <= height):
        raise ValueError("Invalid pixel coordinates")
    return (x, y, u, v), f"{x/width},{y/height},{u/width},{v/height}"


def experiment(manifest):
    labels = set(model.config.id2label.values())
    rows = []
    seen = set()
    with manifest.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            path = (manifest.parent / row["image"]).resolve()
            label = row["label"]
            if path in seen or label not in labels:
                raise ValueError(f"Repeated path or unsupported label for {path}")
            seen.add(path)
            with Image.open(path) as photo:
                w, h = ImageOps.exif_transpose(photo).size
            a, badge = rectangle(row["badge"], w, h)
            b, control = rectangle(row["control"], w, h)
            if (a[2]-a[0], a[3]-a[1]) != (b[2]-b[0], b[3]-b[1]):
                raise ValueError("Match the two rectangle dimensions")
            if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
                raise ValueError("Choose a control away from the badge")
            raw = path.read_bytes()
            original, hidden = compare(raw, badge)
            other = compare(raw, control)[1]
            result = {}
            for key, prediction in zip(("original", "badge", "control"), (original, hidden, other)):
                names = [item[0] for item in prediction["top"]]
                result[key] = names[0]
                result[key+"_top1"] = int(label == names[0])
                result[key+"_top3"] = int(label in names)
            rows.append(result)
            print(path.name, result)
    if not rows:
        raise ValueError("Empty manifest")
    n = len(rows)
    print("Photos", n)
    for mode in ("original", "badge", "control"):
        for k in ("top1", "top3"):
            print(mode, k, f"{sum(r[mode+'_'+k] for r in rows)/n:.1%}")
        print("Changed winners", sum(r[mode] != r["original"] for r in rows))
    gap = sum(r["control_top1"] - r["badge_top1"] for r in rows) / n
    print(f"Control minus badge top-1 accuracy: {gap*100:+.2f} percentage points")


if __name__ == "__main__":
    experiment(Path(sys.argv[1]))
