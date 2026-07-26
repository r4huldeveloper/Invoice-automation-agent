from fastapi import FastAPI, File, UploadFile, HTTPException
from PIL import Image
import io
import tempfile
import os
import fitz
from paddleocr import PaddleOCR

app = FastAPI()

# CPU; first request may download models (slow once)
ocr = PaddleOCR(use_angle_cls=True, lang="en", use_gpu=False, show_log=False)

def paddle_image_bytes(data: bytes) -> str:
    img = Image.open(io.BytesIO(data))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "page.png")
        img.save(path, "PNG")
        result = ocr.ocr(path, cls=True)
    lines = []
    if result:
        for page in result:
            if not page:
                continue
            for line in page:
                if line and len(line) > 1 and line[1]:
                    lines.append(str(line[1][0]))
    return "\n".join(lines).strip()

def pdf_text(data: bytes) -> str:
    doc = fitz.open(stream=data, filetype="pdf")
    parts = []
    for page in doc:
        parts.append(page.get_text("text"))
    doc.close()
    text = "\n".join(parts).strip()
    if len(text) >= 40:
        return text
    # scanned PDF → render pages → PaddleOCR
    doc = fitz.open(stream=data, filetype="pdf")
    ocr_parts = []
    for page in doc:
        pix = page.get_pixmap(dpi=200)
        ocr_parts.append(paddle_image_bytes(pix.tobytes("png")))
    doc.close()
    return "\n".join(ocr_parts).strip()

@app.get("/health")
def health():
    return {"ok": True, "engine": "paddleocr"}

@app.post("/extract")
async def extract(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    name = (file.filename or "").lower()
    mime = (file.content_type or "").lower()
    try:
        if "pdf" in mime or name.endswith(".pdf"):
            text = pdf_text(data)
        else:
            text = paddle_image_bytes(data)
    except Exception as e:
        raise HTTPException(500, f"Extract failed: {e}")
    if not text:
        raise HTTPException(422, "No text extracted")
    return {"text": text}