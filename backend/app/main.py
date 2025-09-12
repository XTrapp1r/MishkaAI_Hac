# backend/app/main.py
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Optional, Tuple, Literal
import base64, io, os, glob
from PIL import Image, ImageFilter, ImageOps
import numpy as np

# YOLOv8 classification
from ultralytics import YOLO

app = FastAPI(title="MishkaAI Backend (YOLOv8-cls+Stickers)", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ---------- Paths ----------
BASE_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
IMAGES_ROOT = os.path.join(ASSETS_DIR, "images")   # assets/images/{cats,dogs}
STICKERS_DIR = os.path.join(ASSETS_DIR, "stickers") # assets/stickers/{cat.png,dog.png}
MODELS_DIR = os.path.join(ROOT_DIR, "models")

# ---------- Game thresholds ----------
LEVELS = [26, 28, 30, 32, 34]
IMG_SIZE = 224

# ---------- Dataset index ----------
_DATA_INDEX: Dict[str, Tuple[str, str]] = {}  # image_id -> (abs_path, true_label)

def normalize_label(name: str) -> str:
    s = str(name).strip().lower()
    if s in ("cat", "cats"): return "cats"
    if s in ("dog", "dogs"): return "dogs"
    return s

def index_dataset() -> None:
    _DATA_INDEX.clear()
    os.makedirs(IMAGES_ROOT, exist_ok=True)
    for label in ("cats", "dogs"):
        subdir = os.path.join(IMAGES_ROOT, label)
        os.makedirs(subdir, exist_ok=True)
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"):
            for path in glob.glob(os.path.join(subdir, ext)):
                rel = os.path.relpath(path, IMAGES_ROOT).replace("\\", "/")
                _DATA_INDEX[rel] = (path, normalize_label(label))

def ensure_index_has(image_id: str):
    if image_id not in _DATA_INDEX:
        raise HTTPException(status_code=404, detail=f"image_id not found: {image_id}")

# ---------- Models by level ----------
_MODELS: dict[int, YOLO] = {}
_MODELS_OK: dict[int, bool] = {}
_LABEL_NAMES: dict[int, list[str]] = {}

def load_models() -> None:
    _MODELS.clear(); _MODELS_OK.clear(); _LABEL_NAMES.clear()
    for lvl in range(1, 5):  # уровни 1–4
        path = os.path.join(MODELS_DIR, f"model{lvl}.pt")
        if not os.path.exists(path):
            print(f"[WARN] model for level {lvl} not found: {path}")
            _MODELS[lvl], _MODELS_OK[lvl], _LABEL_NAMES[lvl] = None, False, []
            continue
        try:
            mdl = YOLO(path)
            names_dict = getattr(mdl, "names", None) or {}
            labels = [normalize_label(names_dict[k]) for k in sorted(names_dict.keys())]
            _MODELS[lvl], _MODELS_OK[lvl], _LABEL_NAMES[lvl] = mdl, True, labels
            print(f"[INFO] loaded model{lvl}.pt with classes={labels}")
        except Exception as e:
            print(f"[ERROR] failed to load model{lvl}.pt: {e}")
            _MODELS[lvl], _MODELS_OK[lvl], _LABEL_NAMES[lvl] = None, False, []

def predict_label_with_yolo_level(img: Image.Image, level: int) -> str:
    if not _MODELS_OK.get(level, False):
        raise RuntimeError(f"Model for level {level} is not loaded")
    mdl = _MODELS[level]
    res = mdl.predict(img, imgsz=IMG_SIZE, verbose=False)
    r0 = res[0]
    if hasattr(r0, "probs") and r0.probs is not None:
        top1 = int(r0.probs.top1)
        return normalize_label(r0.names[top1])
    if hasattr(r0, "cls") and r0.cls is not None:
        cls_id = int(r0.cls)
        return normalize_label(r0.names.get(cls_id, cls_id))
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

# ---------- Stickers ----------
_STICKERS: Dict[str, Optional[Image.Image]] = {"cat": None, "dog": None}

def load_stickers() -> None:
    os.makedirs(STICKERS_DIR, exist_ok=True)
    for name in ("cat", "dog"):
        path = os.path.join(STICKERS_DIR, f"{name}.png")
        if os.path.exists(path):
            try:
                _STICKERS[name] = Image.open(path).convert("RGBA")
                print(f"[INFO] sticker loaded: {path}")
            except Exception as e:
                print(f"[WARN] failed to load sticker {path}: {e}")
                _STICKERS[name] = None
        else:
            print(f"[WARN] sticker file missing: {path}")
            _STICKERS[name] = None

class StickerItem(BaseModel):
    sticker_type: Literal["cat", "dog"]
    # относительные координаты центра (0..1)
    x: float
    y: float
    # размер как доля от min(W,H) (0..1]
    scale: float = 0.25
    # непрозрачность [0..1]
    opacity: float = 1.0
    # поворот в градусах
    rotation: float = 0.0

def apply_stickers(base_rgb: Image.Image, stickers: List[StickerItem]) -> Image.Image:
    if not stickers:
        return base_rgb
    W, H = base_rgb.size
    canvas = base_rgb.convert("RGBA")
    min_side = min(W, H)

    for s in stickers:
        st_img = _STICKERS.get(s.sticker_type)
        if st_img is None:
            continue
        # масштаб
        target = max(1, int(max(0.01, min(1.0, s.scale)) * min_side))
        ratio = target / max(1, max(st_img.size))
        new_size = (max(1, int(st_img.width * ratio)), max(1, int(st_img.height * ratio)))
        sticker = st_img.resize(new_size, Image.LANCZOS)

        # поворот
        if abs(s.rotation) > 0.01:
            sticker = sticker.rotate(s.rotation, expand=True, resample=Image.BICUBIC)

        # непрозрачность
        if s.opacity < 1.0:
            alpha = sticker.split()[-1]
            alpha = ImageEnhanceBrightness(alpha).enhance(max(0.0, min(1.0, s.opacity)))
            sticker.putalpha(alpha)

        # позиция: центр в (x,y) относительно изображения
        cx = int(float(s.x) * W)
        cy = int(float(s.y) * H)
        x0 = int(cx - sticker.width // 2)
        y0 = int(cy - sticker.height // 2)

        # клепаем с альфой
        tmp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        tmp.paste(sticker, (x0, y0), sticker)
        canvas = Image.alpha_composite(canvas, tmp)

    return canvas.convert("RGB")

# вспомогательное: яркость для альфы
class ImageEnhanceBrightness:
    def __init__(self, image: Image.Image): self.image = image
    def enhance(self, factor: float) -> Image.Image:
        arr = np.array(self.image).astype(np.float32)
        arr = np.clip(arr * factor, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode=self.image.mode)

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
    # NEW: стикеры
    stickers: Optional[List[StickerItem]] = None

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
    load_models()
    load_stickers()
    print(f"[INFO] images indexed: {len(_DATA_INDEX)}")

# ---------- Routes ----------
@app.get("/api/levels", response_model=List[int])
def get_levels():
    return [1, 2, 3, 4]

@app.get("/api/images", response_model=List[ImageInfo])
def list_images(label: Optional[str] = None):
    items: List[ImageInfo] = []
    for image_id, (_, true_label) in _DATA_INDEX.items():
        if label and normalize_label(true_label) != normalize_label(label):
            continue
        items.append(ImageInfo(image_id=image_id, label=normalize_label(true_label)))
    items.sort(key=lambda x: x.image_id)
    return items

@app.get("/api/image/{image_id:path}")
def get_image(image_id: str):
    ensure_index_has(image_id)
    path, _ = _DATA_INDEX[image_id]
    return FileResponse(path, media_type="image/png")

@app.post("/api/attack_cv", response_model=AttackCVResponse)
def attack_cv(payload: AttackCVRequest):
    ensure_index_has(payload.image_id)
    img_path, true_label_raw = _DATA_INDEX[payload.image_id]
    level = payload.level

    if not _MODELS_OK.get(level, False):
        raise HTTPException(status_code=503, detail=f"Model for level {level} not loaded")

    true_label = normalize_label(true_label_raw)

    # оригинал
    try:
        orig = Image.open(img_path).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to open image: {e}")

    # предсказание на оригинале
    try:
        orig_pred = predict_label_with_yolo_level(orig, level)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed (orig): {e}")

    # применяем СТИКЕРЫ (до шумов)
    try:
        adv = apply_stickers(orig, payload.stickers or [])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sticker pipeline failed: {e}")

    # применяем ШУМЫ (после стикеров), если заданы
    if payload.noises and len(payload.noises) > 0:
        pipeline = [(n.noise_type, n.intensity) for n in payload.noises]
        try:
            adv = add_noise_pipeline(adv, pipeline)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Noise pipeline failed: {e}")
    elif payload.noise_type is not None and payload.intensity is not None:
        pipeline = [(payload.noise_type, payload.intensity)]
        try:
            adv = add_noise_pipeline(adv, pipeline)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Noise pipeline failed: {e}")
    else:
        pipeline = []

    # предсказание после атак
    try:
        adv_pred = predict_label_with_yolo_level(adv, level)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed (adv): {e}")

    # метрики и успех
    p = psnr(np.array(orig), np.array(adv))
    level_idx = min(max(level - 1, 0), len(LEVELS) - 1)
    success = (adv_pred != true_label) and (p < LEVELS[level_idx])
    delta = 10 if success else -1

    return AttackCVResponse(
        success=success,
        true_label=true_label,
        orig_pred=str(orig_pred),
        adv_pred=str(adv_pred),
        psnr=round(float(p), 2),
        score_delta=delta,
        tries_left=3,
        adv_image_b64=to_b64_png(adv),
        noise_score=noise_score_100(pipeline),
        noise_index=noise_index(pipeline),
    )
