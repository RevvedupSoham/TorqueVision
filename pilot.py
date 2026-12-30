"""Run the fixed Stanford Cars pilot without publishing dataset photos."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "data" / "pilot"
REVISION = "9abf6cf7d6dfa7b95152a0d6e791ea9435b47a40"
HASHES = (
    "ddb15e6a44573203cc1be170be2f05d1e34b22532d37579a6d53cfd05c21485a",
    "22c54046e4beaeb01d4a6daa72a39c5af50feda6850dbf2b0f784cabf865ccaa",
)
SEED = 42


def shards(download):
    import pyarrow.parquet as pq

    CACHE.mkdir(parents=True, exist_ok=True)
    for i, expected in enumerate(HASHES):
        path = CACHE / f"test{i}.pq"
        if not path.exists() and download:
            url = (f"https://huggingface.co/datasets/tanganke/stanford_cars/resolve/"
                   f"{REVISION}/data/test-{i:05d}-of-00002.parquet")
            tmp = path.with_suffix(".part")
            with urlopen(url, timeout=180) as src, tmp.open("wb") as out:
                shutil.copyfileobj(src, out)
            tmp.replace(path)
        if not path.exists():
            raise FileNotFoundError("Run with --download to fetch the pinned test shards")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {path}. Move the file and retry.")
        yield pq.ParquetFile(path)


def select(labels):
    rng = random.Random(SEED)
    pools = [[] for _ in range(196)]
    for index, label in enumerate(labels):
        pools[label].append(index)
    return sorted(index for pool in pools for index in rng.sample(pool, 2))


def prepare(download):
    parts = list(shards(download))
    labels = [n for part in parts for n in part.read(columns=["label"])["label"].to_pylist()]
    if len(labels) != 8041:
        raise ValueError("Unexpected test split")
    indices = select(labels)
    selected = set(indices)
    cursor = 0
    seen = set()
    import pyarrow as pa
    for part in parts:
        for group in range(part.num_row_groups):
            end = cursor + part.metadata.row_group(group).num_rows
            wanted = sorted(selected.intersection(range(cursor, end)))
            if wanted:
                table = part.read_row_group(group, columns=["image"], use_threads=False)
                for index in wanted:
                    raw = table.column(0)[index-cursor].as_py()["bytes"]
                    digest = hashlib.sha256(raw).digest()
                    if digest in seen:
                        raise ValueError(f"Repeated file bytes at {index}")
                    seen.add(digest)
                    (CACHE / f"{index:04d}.jpg").write_bytes(raw)
                del table
                pa.default_memory_pool().release_unused()
            cursor = end
    rows = [(f"{i:04d}", labels[i]) for i in indices]
    (CACHE / "selection.json").write_text(json.dumps(rows))
    return rows


def rank(scores, target):
    order = scores.argsort(descending=True)
    return dict(top3=order[:3].tolist(), rank=int((order == target).nonzero()[0, 0])+1,
                score=round(float(scores[target]), 7))


def run(rows, dest):
    import torch
    from app import model, processor, DEVICE, decode, SOURCE, OPTIONS

    dest.mkdir(parents=True, exist_ok=True)
    metrics = []
    for start in range(0, len(rows), 4):
        group = rows[start:start+4]
        photos = [decode((CACHE / f"{i}.jpg").read_bytes()) for i, _ in group]
        pixels = processor(images=photos, return_tensors="pt").pixel_values
        with torch.inference_mode():
            scores = model(pixel_values=pixels.to(DEVICE)).logits.softmax(-1).cpu()
        for (i, target), values in zip(group, scores):
            metrics.append(dict(row=i, target=target, **rank(values, target)))
        if start % 40 == 0:
            print("Evaluated", len(metrics), flush=True)
    data = dict(dataset_revision=REVISION, seed=SEED, model=Path(SOURCE).name,
                revision=OPTIONS.get("revision"), torch=str(torch.__version__),
                labels=model.config.id2label, images=metrics)
    for k in (1, 3):
        data[f"correct_at_{k}"] = sum(m["rank"] <= k for m in metrics)
        print("Top", k, data[f"correct_at_{k}"], "/", len(metrics))
    (dest / "pilot.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    selection = prepare(args.download)
    if not args.prepare_only:
        run(selection, args.output)
