# backend/app/main.py
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Optional, Tuple
import base64, io, os, glob
from PIL import Image, ImageFilter
import numpy as np

# YOLOv8 classification
from ultralytics import YOLO

app = FastAPI(title="MishkaAI Backend (YOLOv8-cls)", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ---------- Paths ----------
BASE_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
IMAGES_ROOT = os.path.join(ASSETS_DIR, "images")  # assets/images/{cats,dogs}
MODELS_DIR = os.path.join(ROOT_DIR, "models")
MODEL_PATH = os.path.join(MODELS_DIR, "model.pt")  # положите сюда .pt

# ---------- Game thresholds ----------
LEVELS = [26, 28, 30, 32, 34]
IMG_SIZE = 224

# ---------- Dataset index ----------
_DATA_INDEX: Dict[str, Tuple[str, str]] = {}  # image_id -> (abs_path, true_label)

def index_dataset() -> None:
    _DATA_INDEX.clear()
    os.makedirs(IMAGES_ROOT, exist_ok=True)
    for label in ("cats", "dogs"):
        subdir = os.path.join(IMAGES_ROOT, label)
        os.makedirs(subdir, exist_ok=True)
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"):
            for path in glob.glob(os.path.join(subdir, ext)):
                rel = os.path.relpath(path, IMAGES_ROOT).replace("\\", "/")
                _DATA_INDEX[rel] = (path, label)

def ensure_index_has(image_id: str):
    if image_id not in _DATA_INDEX:
        raise HTTPException(status_code=404, detail=f"image_id not found: {image_id}")

# ---------- Model (YOLOv8 cls) ----------
_model: Optional[YOLO] = None
_model_ok: bool = False
_label_names: List[str] = []

def load_model() -> None:
    global _model, _model_ok, _label_names
    if not os.path.exists(MODEL_PATH):
        print(f"[WARN] model.pt not found: {MODEL_PATH}")
        _model, _model_ok, _label_names = None, False, []
        return
    try:
        _model = YOLO(MODEL_PATH)
        names_dict = getattr(_model, "names", None) or {}
        _label_names = [names_dict[k] for k in sorted(names_dict.keys())]
        _model_ok = True
        print(f"[INFO] YOLOv8 cls loaded. classes={_label_names}")
    except Exception as e:
        print(f"[ERROR] Failed to load YOLOv8 cls: {e}")
        _model, _model_ok, _label_names = None, False, []

def predict_label_with_yolo(img: Image.Image) -> str:
    assert _model_ok and _model is not None
    res = _model.predict(img, imgsz=IMG_SIZE, verbose=False)
    r0 = res[0]
    if hasattr(r0, "probs") and r0.probs is not None:
        top1 = int(r0.probs.top1)
        name = r0.names[top1]
        return str(name)
    if hasattr(r0, "cls") and r0.cls is not None:
        cls_id = int(r0.cls)
        return str(r0.names.get(cls_id, cls_id))
    return "unknown"

# ---------- Utils ----------
def psnr(img1: np.ndarray, img2: np.ndarray) -> float:
    mse = np.mean((img1.astype(np.float32) - img2.astype(np.float32)) ** 2)
    if mse == 0: return 99.0
    PIXEL_MAX = 255.0
    import math
    return 20 * math.log10(PIXEL_MAX / math.sqrt(mse))

def to_b64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")

# ---------- Noises ----------
def add_noise(img: Image.Image, noise_type: str, intensity: float) -> Image.Image:
    arr = np.array(img).astype(np.float32)
    intensity = max(0.0, min(1.0, float(intensity)))

    if noise_type == "gaussian":
        std = max(1, intensity * 50)
        noise = np.random.normal(0, std, arr.shape)
        arr = np.clip(arr + noise, 0, 255)
        return Image.fromarray(arr.astype(np.uint8))

    if noise_type == "saltpepper":
        prob = intensity * 0.2
        mask = np.random.rand(*arr.shape[:2])
        arr[mask < prob/2] = 0
        arr[(mask >= prob/2) & (mask < prob)] = 255
        return Image.fromarray(arr.astype(np.uint8))

    if noise_type == "blur":
        radius = max(0.1, intensity * 4)
        return img.filter(ImageFilter.GaussianBlur(radius=radius))

    if noise_type == "swap":
        shift = int(max(1, intensity * 10))
        rolled = np.roll(arr, shift=shift, axis=1)
        return Image.fromarray(rolled.astype(np.uint8))

    return img

def add_noise_pipeline(img: Image.Image, noises: List[Tuple[str, float]]) -> Image.Image:
    out = img
    for ntype, inten in noises:
        out = add_noise(out, ntype, inten)
    return out

# ---------- Noise score/index ----------
NOISE_WEIGHTS = {"gaussian": 1.0, "saltpepper": 1.1, "blur": 0.8, "swap": 0.6}
E_MAX = 2.5

def noise_index(pipeline: List[Tuple[str, float]]) -> float:
    s = 0.0
    for ntype, inten in pipeline:
        w = NOISE_WEIGHTS.get(ntype, 1.0)
        inten = max(0.0, min(1.0, float(inten)))
        s += w * (inten ** 1.2)
    synergy = 0.15 * max(0, len(pipeline) - 1)
    e_eff = s * (1.0 + synergy)
    return float(min(1.0, e_eff / E_MAX))

def noise_score_100(pipeline: List[Tuple[str, float]]) -> int:
    score = int(round(100 * (1.0 - noise_index(pipeline))))
    return max(0, min(100, score))

# ---------- Schemas ----------
class NoiseItem(BaseModel):
    noise_type: str
    intensity: float

class AttackCVRequest(BaseModel):
    level: int
    image_id: str
    noises: Optional[List[NoiseItem]] = None
    noise_type: Optional[str] = None  # legacy
    intensity: Optional[float] = None

class AttackCVResponse(BaseModel):
    success: bool
    true_label: str
    orig_pred: str
    adv_pred: str
    psnr: float
    score_delta: int
    tries_left: int
    adv_image_b64: str
    noise_score: int
    noise_index: float

class ImageInfo(BaseModel):
    image_id: str
    label: str

# ---------- Startup ----------
@app.on_event("startup")
def _startup():
    index_dataset()
    load_model()
    print(f"[INFO] images indexed: {len(_DATA_INDEX)}, model_ok={_model_ok}")

# ---------- Routes ----------
@app.get("/api/levels", response_model=List[int])
def get_levels():
    return LEVELS

@app.get("/api/images", response_model=List[ImageInfo])
def list_images(label: Optional[str] = None):
    items: List[ImageInfo] = []
    for image_id, (_, true_label) in _DATA_INDEX.items():
        if label and true_label != label:
            continue
        items.append(ImageInfo(image_id=image_id, label=true_label))
    items.sort(key=lambda x: x.image_id)
    return items

@app.get("/api/image/{image_id:path}")
def get_image(image_id: str):
    ensure_index_has(image_id)
    path, _ = _DATA_INDEX[image_id]
    return FileResponse(path, media_type="image/png")

@app.post("/api/attack_cv", response_model=AttackCVResponse)
def attack_cv(payload: AttackCVRequest):
    # Требуем модель
    if not _model_ok or _model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model is not loaded (YOLOv8 cls). Put model.pt into backend/models/ and ensure dependencies."
        )

    ensure_index_has(payload.image_id)
    img_path, true_label = _DATA_INDEX[payload.image_id]

    # пайплайн шумов
    if payload.noises and len(payload.noises) > 0:
        pipeline = [(n.noise_type, n.intensity) for n in payload.noises]
    elif payload.noise_type is not None and payload.intensity is not None:
        pipeline = [(payload.noise_type, payload.intensity)]
    else:
        raise HTTPException(status_code=400, detail="Provide 'noises' or legacy 'noise_type'+'intensity'.")

    # оригинал
    try:
        orig = Image.open(img_path).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to open image: {e}")

    # предсказание оригинала
    try:
        orig_pred = predict_label_with_yolo(orig)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed (orig): {e}")

    # шумим
    try:
        adv = add_noise_pipeline(orig, pipeline)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Noise pipeline failed: {e}")

    # предсказание после шума
    try:
        adv_pred = predict_label_with_yolo(adv)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed (adv): {e}")

    # метрики
    p = psnr(np.array(orig), np.array(adv))
    level_idx = min(max(payload.level - 1, 0), len(LEVELS) - 1)

    def norm_name(s: str) -> str:
        s = str(s).strip().lower()
        if s in ("cat", "cats"): return "cats"
        if s in ("dog", "dogs"): return "dogs"
        return s

    success = (norm_name(adv_pred) != norm_name(true_label)) and (p < LEVELS[level_idx])
    delta = 10 if success else -1

    n_index = noise_index(pipeline)
    n_score = noise_score_100(pipeline)

    return AttackCVResponse(
        success=success,
        true_label=true_label,
        orig_pred=str(orig_pred),
        adv_pred=str(adv_pred),
        psnr=round(float(p), 2),
        score_delta=delta,
        tries_left=3,
        adv_image_b64=to_b64_png(adv),
        noise_score=n_score,
        noise_index=n_index,
    )
