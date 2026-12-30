"""TorqueVision | local paired vehicle classification."""
import io
import os
from pathlib import Path

import torch
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from PIL import Image, ImageDraw, ImageOps
from starlette.concurrency import run_in_threadpool
from transformers import ViTForImageClassification, ViTImageProcessor

SOURCE = os.environ.get("TV_MODEL", "kanaksar/carcheck-vit-stanford-cars")
OPTIONS = {} if "TV_MODEL" in os.environ else dict(revision="e0c1425218be438e9c9742a455e4873adfe30a4c")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
torch.set_num_threads(min(4, torch.get_num_threads()))
processor = ViTImageProcessor.from_pretrained(SOURCE, **OPTIONS)
model = ViTForImageClassification.from_pretrained(
    SOURCE, use_safetensors=True, **OPTIONS
).eval().to(DEVICE)
app = FastAPI()


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/labels")
def labels():
    return {"device": DEVICE, "classes": list(model.config.id2label.values())}


@torch.inference_mode()
def compare(raw, boxes):
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as src:
            if src.width * src.height > 25_000_000:
                raise HTTPException(413, "Choose a photo under 25 megapixels.")
            original = ImageOps.exif_transpose(src).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "Choose a valid JPEG, PNG or WebP photo.")
    images = [original]
    if boxes:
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
    pixels = processor(images=images, return_tensors="pt").pixel_values
    scores = model(pixel_values=pixels.to(DEVICE)).logits.softmax(-1).cpu()
    leader = scores[0].argmax().item()
    return [{"top": [[model.config.id2label[i], row[i].item()]
                     for i in row.topk(3).indices.tolist()],
             "original_leader_score": row[leader].item()} for row in scores]


@app.post("/compare")
async def predict(request: Request, boxes: str = ""):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 12_000_000:
            raise HTTPException(413, "Choose a photo under 12 MB.")
    return await run_in_threadpool(compare, raw, boxes)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
