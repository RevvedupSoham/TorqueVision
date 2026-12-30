# TorqueVision
*Intelligence in every curve*

How much does a badge matter when identifying a car? TorqueVision runs the same vehicle classifier on an original photo and a copy with regions you select covered. Compare the three highest-scoring labels and the change in the original winner's score.

## Run locally on Windows

Use Python 3.11 or 3.12. From the project folder in PowerShell, run

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:8000 once startup completes. The first run downloads about 344 MB of model weights from Hugging Face in addition to Python dependencies. CPU works. A CUDA-enabled PyTorch installation uses the GPU automatically. To use a local copy, set TV_MODEL to a directory containing the model configuration, processor configuration and safetensors weights before launching.

## Try a badge test

1. Check the supported labels at the bottom of the page. Pick a well-lit photo with one vehicle filling most of the frame.
2. Drag rectangles over visible badges and model lettering. Use Undo mask to refine the selection.
3. Compare both views. A score change measures sensitivity to the covered region, which may also contain body details. The local server processes photos in memory.

## Baseline and limitations

This prototype uses [kanaksar/carcheck-vit-stanford-cars](https://huggingface.co/kanaksar/carcheck-vit-stanford-cars) with a pinned revision, PyTorch, Transformers and FastAPI. The model repository lists Apache 2.0. No weights or dataset images are distributed here.

The pretrained Vision Transformer always chooses among 196 Stanford Cars labels. It can confidently mislabel newer vehicles, unsupported Indian models, unusual crops and even non-car photos. Scores are softmax outputs. They do not establish the probability of a correct identification. No custom training or logo-independent accuracy claim yet.

## Next experiment

Collect labelled photos with permission, grouping shots of each physical car together to prevent leakage. Reserve unseen cars for testing. Record top-1 and top-3 accuracy on the same images before and after masking badges, with an equal-area control mask away from the badge. Report sample counts, prediction flips and per-view results. Compare the baseline with a model fine-tuned using masked training examples.

## Smoke test

Run `python smoke.py path/to/photo.jpg` in the installed environment. This checks the single and paired inference paths and invalid masks. Use a photo outside the repository.

## Paired benchmark

Run `python benchmark.py data/test.csv` using a CSV with this layout. Replace the illustrative coordinates with real annotations.

```csv
image,label,badge,control
car.jpg,AM General Hummer SUV 2000,"40,22,48,27","60,22,68,27"
```

Coordinates are left, top, right, bottom in pixels after applying image orientation. Paths are relative to the CSV. Pick one visible badge per photo and a same-size non-overlapping control on the vehicle away from text or other badges. Record the exact supported label. Use the same test set across models and keep it out of training. This measures sensitivity to a single selected region. Other logos can remain visible. A positive gap means hiding the badge hurt more than hiding the control, averaged across this sample. A small gap alone can also occur when both predictions are wrong.
