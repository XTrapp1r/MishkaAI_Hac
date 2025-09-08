from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Optional, Tuple
import base64, io, os, glob, sys, types
from PIL import Image, ImageFilter
import numpy as np

# joblib может отсутствовать в окружении — отработаем фолбэком
try:
    import joblib  # type: ignore
except Exception:  # pragma: no cover
    joblib = None  # type: ignore

app = FastAPI(title="MishkaAI Backend", version="0.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

BASE_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
IMAGES_ROOT = os.path.join(ASSETS_DIR, "images")  # assets/images/{cats,dogs}
MODELS_DIR = os.path.join(ROOT_DIR, "models")

LEVELS = [26, 28, 30, 32, 34]  # PSNR пороги
IMG_SIZE = (224, 224)

# --------- Индексация датасета ---------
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

# --------- Модель ---------
_model = None
_model_ok = False
_label_names: Optional[List[str]] = None

def _try_monkeypatch_missing_modules(missing: str) -> None:
    base = missing.split(".")[0]
    if base not in sys.modules:
        sys.modules[base] = types.ModuleType(base)

def load_model():
    global _model, _label_names, _model_ok
    model_path = os.path.join(MODELS_DIR, "model.pkl")
    if not os.path.exists(model_path) or joblib is None:
        print("[WARN] model not available; using fallback")
        _model_ok = False
        _model = None
        _label_names = None
        return
    try:
        _model = joblib.load(model_path)
        _model_ok = True
    except ModuleNotFoundError as e:
        missing = str(e).split("'")[1] if "'" in str(e) else str(e)
        print(f"[WARN] Missing module {missing}; monkeypatch try…")
        _try_monkeypatch_missing_modules(missing)
        try:
            _model = joblib.load(model_path)
            _model_ok = True
            print("[INFO] Model loaded after monkeypatch.")
        except Exception as e2:
            print(f"[WARN] Still failed: {e2}; fallback mode")
            _model_ok = False
            _model = None
    except Exception as e:
        print(f"[WARN] load failed: {e}; fallback mode")
        _model_ok = False
        _model = None

    if _model_ok and hasattr(_model, "classes_"):
        _label_names = [str(c) for c in list(_model.classes_)]
    else:
        _label_names = None

def ensure_index_has(image_id: str):
    if image_id not in _DATA_INDEX:
        raise HTTPException(status_code=404, detail=f"image_id not found: {image_id}")

# --------- Утилиты ---------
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

def preprocess_for_sklearn(img: Image.Image) -> np.ndarray:
    img = img.convert("RGB").resize(IMG_SIZE, Image.BILINEAR)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr = arr.reshape(1, -1)
    return arr

def predict_label_with_model(img: Image.Image) -> str:
    x = preprocess_for_sklearn(img)
    y = _model.predict(x)[0]  # type: ignore
    return str(y)

def predict_label_fallback(img: Image.Image, true_label: Optional[str]=None) -> str:
    return str(true_label) if true_label is not None else ("cats" if np.asarray(img.convert("L")).mean() > 127 else "dogs")

# --------- Шумы ---------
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

# --------- Итоговый индекс и балл шума ---------
# Идея: суммарная «энергия шума» E = sum(w[type] * intensity^1.2), с синергией за количество шумов.
# Нормировка: E_norm = min(1, E_eff / E_MAX), где E_MAX ~ 2.5 (эмпирически).
# Балл (0..100): noise_score = round(100 * (1 - E_norm)).
NOISE_WEIGHTS = {
    "gaussian": 1.0,
    "saltpepper": 1.1,
    "blur": 0.8,
    "swap": 0.6,
}
E_MAX = 2.5  # калибровка «очень много и сильно» ≈ 0 баллов

def noise_index(noises: List[Tuple[str, float]]) -> float:
    s = 0.0
    for ntype, inten in noises:
        w = NOISE_WEIGHTS.get(ntype, 1.0)
        s += w * (max(0.0, min(1.0, float(inten))) ** 1.2)
    synergy = 0.15 * max(0, len(noises) - 1)  # +15% за каждый шум сверх первого
    e_eff = s * (1.0 + synergy)
    e_norm = min(1.0, e_eff / E_MAX)
    return float(e_norm)

def noise_score_100(noises: List[Tuple[str, float]]) -> int:
    e_norm = noise_index(noises)
    score = int(round(100 * (1.0 - e_norm)))
    return max(0, min(100, score))

# --------- Схемы ---------
class NoiseItem(BaseModel):
    noise_type: str
    intensity: float  # 0..1

class AttackCVRequest(BaseModel):
    level: int
    image_id: str
    noises: Optional[List[NoiseItem]] = None
    # legacy:
    noise_type: Optional[str] = None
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
    noise_score: int          # ✅ 0..100 (чем больше шумов/интенсивнее — тем меньше)
    noise_index: float        # ✅ 0..1 (нормированный показатель «энергии шума»)

class ImageInfo(BaseModel):
    image_id: str
    label: str

# --------- Старт ---------
@app.on_event("startup")
def _startup():
    index_dataset()
    load_model()
    print(f"[INFO] images indexed: {len(_DATA_INDEX)}, model_ok={_model_ok}")

# --------- Роуты ---------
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
    ensure_index_has(payload.image_id)
    img_path, true_label = _DATA_INDEX[payload.image_id]

    # пайплайн шумов
    if payload.noises and len(payload.noises) > 0:
        pipeline = [(n.noise_type, n.intensity) for n in payload.noises]
    elif payload.noise_type is not None and payload.intensity is not None:
        pipeline = [(payload.noise_type, payload.intensity)]
    else:
        raise HTTPException(status_code=400, detail="Provide 'noises' array or legacy 'noise_type'+'intensity'.")

    # оригинал
    orig = Image.open(img_path).convert("RGB")
    try:
        orig_label = predict_label_with_model(orig) if _model_ok else predict_label_fallback(orig, true_label=true_label)
    except Exception as e:
        print(f"[WARN] Model inference failed (orig): {e}; fallback")
        orig_label = predict_label_fallback(orig, true_label=true_label)

    # шумим
    adv = add_noise_pipeline(orig, pipeline)
    try:
        # если нет модели — простая эвристика: при «сильном» шуме сдвигаем метку
        if _model_ok:
            adv_label = predict_label_with_model(adv)
        else:
            flip = any(i >= 0.5 for _, i in pipeline)
            adv_label = ("dogs" if true_label == "cats" else "cats") if flip else true_label
    except Exception as e:
        print(f"[WARN] Model inference failed (adv): {e}; fallback")
        flip = any(i >= 0.5 for _, i in pipeline)
        adv_label = ("dogs" if true_label == "cats" else "cats") if flip else true_label

    # метрики
    p = psnr(np.array(orig), np.array(adv))
    level_idx = min(max(payload.level - 1, 0), len(LEVELS) - 1)
    success = (adv_label != true_label) and (p < LEVELS[level_idx])
    delta = 10 if success else -1

    # итог по шумам
    n_index = noise_index(pipeline)   # 0..1
    n_score = noise_score_100(pipeline)  # 0..100

    return AttackCVResponse(
        success=success,
        true_label=true_label,
        orig_pred=str(orig_label),
        adv_pred=str(adv_label),
        psnr=round(float(p), 2),
        score_delta=delta,
        tries_left=3,
        adv_image_b64=to_b64_png(adv),
        noise_score=n_score,
        noise_index=n_index
    )
