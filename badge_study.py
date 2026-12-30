"""Test one badge and one size-matched control per annotated pilot image."""
import argparse
import csv
import json
from pathlib import Path

from PIL import ImageDraw

from pilot import CACHE, ROOT, rank


def validate(a, b, width, height):
    for x, y, u, v in (a, b):
        if not (0 <= x < u <= width and 0 <= y < v <= height):
            raise ValueError("Rectangle outside image")
    if (a[2]-a[0], a[3]-a[1]) != (b[2]-b[0], b[3]-b[1]):
        raise ValueError("Rectangle sizes differ")
    if max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3]):
        raise ValueError("Overlapping masks")


def mask(photo, box):
    x, y, u, v = box
    copy = photo.copy()
    ImageDraw.Draw(copy).rectangle((x, y, u-1, v-1), fill="#12161c")
    return copy


def summarise(rows):
    if not rows:
        raise ValueError("No observations")
    summary = {}
    for mode in ("original", "badge", "control"):
        summary[mode] = {
            "correct_at_1": sum(r[mode]["rank"] == 1 for r in rows),
            "correct_at_3": sum(r[mode]["rank"] <= 3 for r in rows),
            "flips": sum(r[mode]["top3"][0] != r["original"]["top3"][0] for r in rows),
            "mean_target_score": round(sum(r[mode]["score"] for r in rows)/len(rows), 6),
        }
    return summary


def evaluate(output):
    import torch
    from app import decode, model, processor, DEVICE, SOURCE, OPTIONS

    selected = dict(json.loads((CACHE / "selection.json").read_text()))
    images = []
    seen = set()
    with (ROOT / "research" / "masks.csv").open(newline="") as f:
        for record in csv.DictReader(f):
            i = record["row"]
            if i in seen or i not in selected:
                raise ValueError("Unknown or repeated row")
            seen.add(i)
            target = selected[i]
            photo = decode((CACHE / f"{i}.jpg").read_bytes())
            boxes = [tuple(map(int, record[k].split(","))) for k in ("badge", "control")]
            validate(*boxes, *photo.size)
            views = [photo] + [mask(photo, b) for b in boxes]
            pixels = processor(images=views, return_tensors="pt").pixel_values
            with torch.inference_mode():
                scores = model(pixel_values=pixels.to(DEVICE)).logits.softmax(-1).cpu()
            result = dict(row=i, target=target)
            for mode, vals in zip(("original", "badge", "control"), scores):
                result[mode] = rank(vals, target)
            images.append(result)
    data = dict(model=Path(SOURCE).name, revision=OPTIONS.get("revision"),
                summary=summarise(images), images=images)
    output.mkdir(parents=True, exist_ok=True)
    (output / "badge.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print(len(images), data["summary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    evaluate(parser.parse_args().output)
