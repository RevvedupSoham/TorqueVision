# Checkpoint 2 — recognition pilot

Open [results.html](../static/results.html) from an extracted copy in any browser. It works offline without Python and reads no user photos. In the running app, select **Explore benchmark results** below the image. The report always shows the recorded baseline, even if a different model is running locally.

## Sample and result

The [Stanford Cars mirror](https://huggingface.co/datasets/tanganke/stanford_cars/tree/9abf6cf7d6dfa7b95152a0d6e791ea9435b47a40) supplies the two test shards in filename order. The [pretrained classifier](https://huggingface.co/kanaksar/carcheck-vit-stanford-cars/tree/e0c1425218be438e9c9742a455e4873adfe30a4c) and dataset use the same ordered labels. Python 3.12's random.Random(42) samples two rows per label in ascending class order from 8,041 test records. The selected 392 files have unique byte hashes. We cannot rule out near-duplicates, related vehicles or overlap with the pretrained model's training set.

| Position of the exact dataset label | Photos | Share |
| --- | ---: | ---: |
| First | 292 | 74.5% |
| Second or third | 55 | 14.0% |
| Outside the first three | 45 | 11.5% |

The correct label appeared among the first three in 347 of 392 cases (88.5%). This describes this balanced sample only. Two photos per label cannot support reliable per-model estimates. It does not test unknown cars or estimate performance on Indian roads.

## When the badge is hidden

I inspected rows at positions 1–48 and 201–224 of the sorted sample, then selected 24 photographs with visible emblems and suitable comparison regions. Each row in [masks.csv](masks.csv) has a manually marked emblem and a second, equally sized rectangle elsewhere on the vehicle. Each mask is applied independently with the same dark fill. Only one emblem is masked. Other identifying details may remain visible.

| Image condition | Correct first | Correct in first three | Changed winner | Mean score for dataset label |
| --- | ---: | ---: | ---: | ---: |
| Original | 19/24 | 21/24 | 0 | 32.5% |
| Badge covered | 19/24 | 22/24 | 4 | 29.7% |
| Control covered | 17/24 | 21/24 | 5 | 26.8% |

One correct answer became incorrect (0045), one incorrect answer became correct (4600), and two wrong answers changed to different wrong answers (0373 and 4511). This explains the unchanged total. Both masks changed the winner on 0045 and 4600. The sample cannot isolate a badge-specific effect. No fine-tuning took place. Keep these examples for inspection, and reserve independent vehicles for future model comparisons.

## Reproduce

Use the project environment from the Windows launcher. The optional download needs about 987 MB for two Parquet files, plus extracted images. Read the source dataset terms before use. Keep data and checkpoints outside Git.

```powershell
$python = ".\.venv\Scripts\python.exe"
Remove-Item Env:TV_MODEL -ErrorAction SilentlyContinue
& $python -m pip install pyarrow==27.0.0
& $python pilot.py --download
& $python badge_study.py
& $python -m unittest test_research
```

The first script verifies SHA-256 hashes and stores the selected files in data/pilot. Repeat without --download to use cached shards. Use --prepare-only to skip model inference when preparing inputs for the badge study. Compare results/pilot.json and results/badge.json with the published [pilot](pilot.json) and [badge](badge.json) files. The measurements used CPU PyTorch 2.8.0 and Transformers 4.57.6. Small numerical changes are possible across hardware.

Each row is a zero-based index in the concatenated test split. target and top3 contain class IDs from the labels dictionary. rank starts at 1. score is the softmax value for the dataset label. Mask coordinates are oriented pixel edges in left, top, right, bottom order, excluding the right and bottom edges. The badge study uses integer coordinates directly. The earlier benchmark.py remains available for custom CSV manifests.

To review the published numbers without downloads, run `python -m unittest test_research`. To regenerate the standalone HTML from the committed JSON files, run `python build_report.py`. These checks verify the report's consistency independently of the model.
