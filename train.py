"""Fine-tune the vehicle classifier with a paired badge consistency objective."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random

import torch
from torch.nn import functional as F
from PIL import ImageDraw

from app import DEVICE, SOURCE, decode, model, processor
from benchmark import rectangle


def examples(path):
    seen = set()
    groups = {}
    splits = {"train": [], "val": []}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            group, split = row["vehicle_id"].strip(), row["split"].strip()
            if not group or split not in splits or groups.setdefault(group, split) != split:
                raise ValueError("Use one split per physical vehicle_id")
            file = (path.parent / row["image"]).resolve()
            digest = hashlib.sha256(file.read_bytes()).digest()
            if digest in seen:
                raise ValueError(f"Duplicate image: {file}")
            seen.add(digest)
            splits[split].append((file, model.config.label2id[row["label"]], row["badge"]))
    if not all(splits.values()):
        raise ValueError("Provide train and val examples")
    return splits


def batch(records):
    clean, hidden, labels = [], [], []
    for file, label, box in records:
        img = decode(file.read_bytes())
        coords, _ = rectangle(box, *img.size)
        altered = img.copy()
        ImageDraw.Draw(altered).rectangle(coords, fill="#12161c")
        clean.append(img)
        hidden.append(altered)
        labels.append(label)
    return (processor(images=clean+hidden, return_tensors="pt").pixel_values.to(DEVICE),
            torch.tensor(labels, device=DEVICE))


def epoch(rows, args, optimizer=None):
    training = optimizer is not None
    model.train(training)
    model.vit.eval()
    if training and args.last_block:
        model.vit.encoder.layer[-1].train()
    counts = [0, 0, 0]
    with torch.set_grad_enabled(training):
        for i in range(0, len(rows), args.batch):
            x, y = batch(rows[i:i+args.batch])
            if training:
                optimizer.zero_grad(set_to_none=True)
            clean, masked = model(pixel_values=x).logits.chunk(2)
            if training:
                loss = F.cross_entropy(clean, y)
                if args.mode == "paired":
                    feedback = F.kl_div(masked.log_softmax(1), clean.detach().softmax(1),
                                        reduction="batchmean")
                    loss = (loss + F.cross_entropy(masked, y)) / 2 + .25 * feedback
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
            a, b = clean.argmax(1), masked.argmax(1)
            for j, metric in enumerate((a == y, b == y, a != b)):
                counts[j] += int(metric.sum())
    return dict(zip(("original", "masked", "flip_rate"), (k/len(rows) for k in counts)))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--epochs", type=int, default=3)
    cli.add_argument("--batch", type=int, default=2)
    cli.add_argument("--last-block", action="store_true")
    cli.add_argument("--mode", choices=["paired", "clean"], default="paired")
    args = cli.parse_args()
    if min(args.batch, args.epochs) < 1:
        cli.error("Batch size and epochs must be positive")
    random.seed(42)
    torch.manual_seed(42)
    data = examples(args.manifest)
    args.output.mkdir(parents=True, exist_ok=False)
    model.vit.requires_grad_(False)
    groups = [{"params": model.classifier.parameters(), "lr": 1e-4}]
    if args.last_block:
        block = model.vit.encoder.layer[-1]
        block.requires_grad_(True)
        groups.append({"params": block.parameters(), "lr": 1e-5})
    optimizer = torch.optim.AdamW(groups)
    history = [epoch(data["val"], args)]
    print("Starting validation", history[0])
    best = -1
    for step in range(1, args.epochs+1):
        random.shuffle(data["train"])
        epoch(data["train"], args, optimizer)
        stats = epoch(data["val"], args)
        print("Epoch", step, stats)
        history.append(stats)
        score = (stats["original"]+stats["masked"])/2
        if score > best:
            best, selected = score, step
            model.save_pretrained(args.output, safe_serialization=True)
            processor.save_pretrained(args.output)
        record = dict(source=SOURCE, mode=args.mode, batch=args.batch, last_block=args.last_block,
                      seed=42, selected_epoch=selected, validation=history,
                      counts={key: len(value) for key, value in data.items()})
        (args.output/"run.json").write_text(json.dumps(record, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
