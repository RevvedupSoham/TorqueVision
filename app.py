"""TorqueVision | local paired vehicle classification."""
import io
import mimetypes
import os
import sys
import socket
import webbrowser
from pathlib import Path

import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from threading import Lock, Timer
from fastapi.responses import FileResponse
from PIL import Image, ImageDraw, ImageOps
from starlette.concurrency import run_in_threadpool
from transformers import ViTForImageClassification, ViTImageProcessor

SOURCE = os.environ.get("TV_MODEL", "kanaksar/carcheck-vit-stanford-cars")
OPTIONS = {} if "TV_MODEL" in os.environ else dict(revision="e0c1425218be438e9c9742a455e4873adfe30a4c")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
torch.set_num_threads(min(4, torch.get_num_threads()))
# Avoid network calls on repeat starts when all pinned files are present.
if OPTIONS:
    from huggingface_hub import try_to_load_from_cache
    files = ("config.json", "preprocessor_config.json", "model.safetensors")
    if all(isinstance(try_to_load_from_cache(SOURCE, name, **OPTIONS), str) for name in files):
        OPTIONS["local_files_only"] = True
processor = ViTImageProcessor.from_pretrained(SOURCE, **OPTIONS)
model = ViTForImageClassification.from_pretrained(
    SOURCE, use_safetensors=True, **OPTIONS
).eval().to(DEVICE)
app = FastAPI()
# Windows MIME registrations vary. Serve the bundled photos consistently.
mimetypes.add_type("image/webp", ".webp")
app.mount("/static", StaticFiles(directory=Path(__file__).with_name("static")))
inference_lock = Lock()


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/labels")
def labels():
    return {"device": DEVICE, "classes": list(model.config.id2label.values())}


def decode(raw):
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as src:
            if src.width * src.height > 25_000_000:
                raise HTTPException(413, "Choose a photo under 25 megapixels.")
            original = ImageOps.exif_transpose(src).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "Choose a valid JPEG, PNG or WebP photo.")
    return original


@torch.inference_mode()
def compare(raw, boxes):
    original = decode(raw)
    images = [original]
    if boxes:
        if boxes.count(";") >= 12:
            raise HTTPException(400, "Use up to 12 masks.")
        masked = original.copy()
        brush = ImageDraw.Draw(masked)
        for box in boxes.split(";"):
            try:
                x, y, u, v = map(float, box.split(","))
                if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
                    raise ValueError
            except ValueError:
                raise HTTPException(400, "Invalid mask coordinates.")
            w, h = masked.size
            brush.rectangle((x*w, y*h, u*w, v*h), fill="#12161c")
        images.append(masked)
    with inference_lock:
        pixels = processor(images=images, return_tensors="pt").pixel_values
        scores = model(pixel_values=pixels.to(DEVICE)).logits.softmax(-1).cpu()
    leader = scores[0].argmax().item()
    return [{"top": [[model.config.id2label[i], row[i].item()]
                     for i in row.topk(3).indices.tolist()],
             "original_leader_score": row[leader].item()} for row in scores]


@torch.inference_mode()
def explain(raw):
    """Measure the original leader's score after occluding each grid tile."""
    pixels = processor(images=decode(raw), return_tensors="pt").pixel_values
    n = 6
    height, width = pixels.shape[-2:]
    with inference_lock:
        def score(batch):
            return model(pixel_values=batch.to(DEVICE)).logits.softmax(-1).cpu()

        original = score(pixels)[0]
        target = int(original.argmax())
        drops = []
        for y in range(n):
            batch = pixels.repeat(n, 1, 1, 1)
            for x in range(n):
                batch[x, :, y*height//n:(y+1)*height//n,
                      x*width//n:(x+1)*width//n] = 0
            drops.extend((original[target] - score(batch)[:, target]).tolist())
    return dict(label=model.config.id2label[target], grid=n, drops=drops)


async def read_photo(request):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 12_000_000:
            raise HTTPException(413, "Choose a photo under 12 MB.")
    return raw


@app.post("/compare")
async def predict(request: Request, boxes: str = ""):
    return await run_in_threadpool(compare, await read_photo(request), boxes)


@app.post("/explain")
async def evidence(request: Request):
    return await run_in_threadpool(explain, await read_photo(request))


def local_socket():
    server = socket.socket()
    try:
        server.bind(("127.0.0.1", 8000))
    except OSError:
        server.bind(("127.0.0.1", 0))
    return server


if __name__ == "__main__":
    with local_socket() as sock:
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        print(f"TorqueVision is starting at {url}  |  Ctrl+C to stop", flush=True)
        if "--open" in sys.argv:
            Timer(1.5, webbrowser.open, args=(url,)).start()
        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1")).run(sockets=[sock])
