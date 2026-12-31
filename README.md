# TorqueVision
*Intelligence in every curve*

How much does a badge matter when identifying a car? TorqueVision runs the same vehicle classifier on an original photo and a copy with regions you select covered. Compare the three highest-scoring labels and the change in the original winner's score.

![AI-generated chartreuse sports coupe used in the dashboard](static/apex.webp)

## Interactive dashboard

Switch between **Photo** and **Edge view** for a contour sweep of the studio car. Edge view uses local image gradients. The headlight and intake labels are illustrative. For an explanation based on the classifier, run a scan and select **Show evidence map**.

### Badge Lab

Open **Badge Lab** directly to try the synthetic Mercedes-Benz SLS AMG. Choose **Badge**, **Headlight** or **Bodywork** to replace the current mask with an equal-sized test region. The badge preset covers the grille star only. The hood emblem stays visible. Drag the divider or use its arrow keys to preview the change. **Compare both views** always evaluates the complete mask, regardless of divider position.

Upload a photo or bring a scan from Identify to draw your own regions. Save each comparison to Garage before changing the mask. A change of −8 pp means the original winner lost eight percentage points. The experiment tests sensitivity to pixels within a rectangle, which can include nearby features.

Use the sliders icon to reduce animation or hide the feature labels. The default follows your system motion preference. The dashboard bundles its images and fonts for offline use. The Barlow and Manrope font licences are in [static/fonts](static/fonts/).

## Checkpoint 2 — recognition results

The pretrained model placed the correct vehicle first on **292 of 392 photos (74.5%)** and in the top three on **347 (88.5%)**. We sampled two photos per supported label from the Stanford Cars test split. These numbers describe the pilot, not accuracy on new vehicles.

**Did the badge matter?** Covering one emblem changed four winners in 24 selected photos. First-choice accuracy stayed at 19/24 because one correct answer was lost and one was gained. Hiding an equally sized patch elsewhere changed five winners. This small comparison leaves the question open.

[Read the study and inspect the data](research/) or [download the standalone results explorer](https://github.com/RevvedupSoham/TorqueVision/raw/refs/heads/main/static/results.html). Open the downloaded HTML in a browser to search predictions, inspect mistakes or compare masks. No setup or model download is needed for the report.

## Checkpoint 1 — local application

Run the local app with **Start-TorqueVision.cmd** on Windows. Extract the entire repository first. The Word files in [docs](docs/) are included in every download of this checkpoint.

| Guide | Contents |
| --- | --- |
| [Getting started](docs/01_Getting_Started.docx) | Windows setup, first prediction, interpreting scores and troubleshooting |
| [Technical guide](docs/02_Technical_Guide.docx) | Model source, request flow, local API and evidence map |
| [Validation and experiments](docs/03_Validation_and_Experiments.docx) | Test scope, release limits and the controlled badge experiment |
| [Recognition pilot](docs/04_Recognition_Pilot.docx) | Checkpoint 2 results, individual prediction changes and limits |

[Windows checkpoint status](https://github.com/RevvedupSoham/TorqueVision/actions/workflows/checkpoint.yml)

## A one-minute walkthrough

1. **Identify** a single vehicle from a photo. Crop out a distracting background or a second car. The three alternatives are live model scores.
2. Select **Show evidence map**. The app replaces one tile at a time with the processor mean colour in a 6 × 6 grid, holding the target label fixed. Orange shows a decrease relative to the unmodified photo. The brightest tile is the largest decrease within this photo. The map cannot determine which semantic feature caused the change.
3. Open **Badge lab**, cover a region and compare both rankings. An unchanged prediction can still be wrong.
4. **Save to Garage** to keep a snapshot of the current report in browser storage or export it as JSON. Raw photos stay out of reports. The server processes images locally in memory. Clearing site data removes saved reports.

The new demo is an AI-generated interpretation of a Lamborghini Aventador. In a CPU test the baseline picked a Lamborghini Gallardo first and the Aventador second. This is a useful example of ambiguity, excluded from evaluation. The weak-match hint uses a 50% display threshold, not a validated rejection rule.

## Run locally on Windows

On **Windows x64**, double-click **Start-TorqueVision.cmd** and keep the terminal open. You do not need to install Python or change PATH. Existing working project environments are reused. If you already cloned the project, close the server, run `git pull --ff-only origin main` from the repository and launch as usual.

On a fresh install, Windows PowerShell downloads a pinned [uv](https://github.com/astral-sh/uv) package from PyPI. The launcher checks the SHA-256 hashes of both the archive and the extracted executable. It then downloads a compatible Python runtime into `.runtime`, creates `.venv`, installs dependencies and loads the model. Allow internet access for the initial setup, including the 344 MB model download. Later launches can run offline with the installed environment and model cache intact.

The AI backend still uses Python. Manual developer setups support 64-bit Python 3.11 through 3.13. The double-click route selects a compatible interpreter automatically. If an existing `.venv` cannot start, the launcher leaves it in place and uses `.runtime\env` instead. In that case, replace `.venv` with `.runtime\env` in the training commands.

The browser opens automatically. If needed, use the URL printed in the terminal, normally http://127.0.0.1:8000. If that port is busy, the app selects a free port. Each port has separate browser storage, so reopen the original address to access its Garage. Press Ctrl+C to stop the server.

From PowerShell in the project directory, choose one command at a time.

| Command | Purpose |
| --- | --- |
| `.\Start-TorqueVision.cmd` | Start the app with automatic runtime setup |
| `.\Start-TorqueVision.cmd --check` | Install if needed and run all seven checks without opening a browser |
| `.\Start-TorqueVision.cmd --repair` | Rerun installation and dependency checks before startup |
| `python launch.py --check` | Run the same checks from Python, including on Linux |

The launcher uses CPU PyTorch by default on Linux. For an existing compatible CUDA environment, run `python app.py --open` directly with the dependencies installed. To test on a local model, set TV_MODEL to its configuration, processor and safetensors directory. The default model works offline once all three files are cached.

## Try a badge test

1. Check the supported labels in Catalogue. Pick a well-lit photo with one vehicle filling most of the frame.
2. Open Badge lab. Drag rectangles over visible badges and model lettering. Use Undo mask to refine the selection.
3. Compare both views. A score change measures sensitivity to the covered region, which may also contain body details. The local server processes photos in memory.

## Baseline and limitations

This prototype uses [kanaksar/carcheck-vit-stanford-cars](https://huggingface.co/kanaksar/carcheck-vit-stanford-cars) with a pinned revision, PyTorch, Transformers and FastAPI. The model repository lists Apache 2.0. No weights or dataset images are distributed here.

The pretrained Vision Transformer always chooses among 196 Stanford Cars labels. It can confidently mislabel newer vehicles, unsupported Indian models, unusual crops and even non-car photos. Scores are softmax outputs. They do not establish the probability of a correct identification. No custom checkpoint is shipped. The small badge pilot does not establish independence from logos.

## Next experiment

Collect a new set of labelled photos with permission, grouping shots of each physical car together to prevent leakage. Reserve unseen cars for testing. Record top-1 and top-3 accuracy on the same images before and after masking badges, with an equal-area control mask away from the badge. Report sample counts, prediction flips and per-view results. Compare the baseline with a model fine-tuned using masked training examples.

## Smoke test

Run `python smoke.py path/to/photo.jpg` in the installed environment. This checks the single and paired inference paths and invalid masks. Use a photo outside the repository.

## Paired benchmark

Run `python benchmark.py data/test.csv` using a CSV with this layout. Replace the illustrative coordinates with real annotations.

```csv
image,label,badge,control
car.jpg,AM General Hummer SUV 2000,"40,22,48,27","60,22,68,27"
```

Coordinates are left, top, right, bottom in pixels after applying image orientation. Paths are relative to the CSV. Pick one visible badge per photo and a same-size non-overlapping control on the vehicle away from text or other badges. Record the exact supported label. Use the same test set across models and keep it out of training. This measures sensitivity to a single selected region. Other logos can remain visible. A positive gap means hiding the badge hurt more than hiding the control, averaged across this sample. A small gap alone can also occur when both predictions are wrong.

## Train a badge-aware classifier

This experiment keeps the pretrained feature extractor and updates the classification head. Optionally unfreeze the last transformer block with `--last-block`. Start with a small batch on limited VRAM. Train only with images you have permission to use.

Create `data/train.csv` with one row per photo. Example rows show the schema only. Replace them with verified data and annotate the visible badge in each photo. Use distinct physical vehicles across train, val and the separate benchmark set. The script rejects identical training files and train/val vehicle ID overlap. You must check near-duplicates and test-set overlap independently.

```csv
image,label,badge,vehicle_id,split
photos/front.jpg,Audi R8 Coupe 2012,"141,98,164,112",r8-001,train
photos/rear.jpg,Audi R8 Coupe 2012,"91,56,124,72",r8-002,val
```

Run from the project folder in PowerShell. Each training destination must be new. The two runs start from the same baseline. The clean control uses ordinary cross-entropy. Paired training averages classification losses for the original and masked views and adds 0.25 times the KL divergence from detached original probabilities to masked probabilities. The consistency term can propagate mistakes. Track accuracy as well as changes of winner.

```powershell
$python = ".\.venv\Scripts\python.exe"
Remove-Item Env:TV_MODEL -ErrorAction SilentlyContinue
& $python train.py data/train.csv results/clean --mode clean
& $python train.py data/train.csv results/paired --mode paired
& $python benchmark.py data/test.csv
$env:TV_MODEL = "results/clean"
& $python benchmark.py data/test.csv
$env:TV_MODEL = "results/paired"
& $python benchmark.py data/test.csv
& $python app.py --open
```

Each run saves validation metrics in run.json and the checkpoint with the highest mean of original and masked validation accuracy among trained epochs. Use the untouched test set only after fixing the experiment. Check whether masked top-1 accuracy improves without sacrificing original accuracy. Report per-class sample counts and failures. The supplied scripts have been exercised with tiny inputs for functionality only. No performance gains are established.

## Development checks

Within the project environment run `python -m unittest test_pipeline test_server` to check image handling, masking, score normalisation and split validation. The tests load the same model as the server. Run the app only on localhost.
