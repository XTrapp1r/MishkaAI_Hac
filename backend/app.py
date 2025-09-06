# backend/app.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from typing import List
import os, io, base64
from glob import glob

import numpy as np
from PIL import Image

from game.cv_noise import (
    ToyCV, TrainedCV,
    apply_noise, psnr_db,
    LEVELS, score_for_level
)

# -------------------- App & CORS --------------------
app = FastAPI(title="AI Security Trainer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],         # Swagger/Streamlit из любого источника
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------- Schemas --------------------
class AttackCVRequest(BaseModel):
    level: int          # 1..len(LEVELS)
    noise_type: str     # 'gaussian' | 'saltpepper' | 'blur' | 'swap'
    intensity: float    # 0..1
    image_id: str       # 'sample_1' (игнорируется, если файла нет)

class AttackCVResponse(BaseModel):
    success: bool
    orig_pred: str
    adv_pred: str
    psnr: float
    score_delta: int
    tries_left: int
    adv_image_b64: str

# -------------------- Paths & Models --------------------
SAMPLES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "sample_images")
)
TRAIN_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "train")
)

trained = TrainedCV()  # если model_cv.pkl есть — будет использоваться
toy = ToyCV()

# -------------------- Helpers --------------------
def _load_default_image() -> Image.Image:
    """
    Пытаемся взять sample_1.(png/jpg/...), если нет — первую картинку из data/train/*/*
    Бросаем HTTP 400, если не найдено ни одной картинки.
    """
    # 1) попытка: data/sample_images/sample_1.*
    for ext in ("png", "jpg", "jpeg", "bmp", "webp"):
        p = os.path.join(SAMPLES_DIR, f"sample_1.{ext}")
        if os.path.exists(p):
            return Image.open(p).convert("RGB")

    # 2) фолбэк: любая из data/train/*/*
    candidates: List[str] = []
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp", "*.webp"):
        candidates.extend(glob(os.path.join(TRAIN_DIR, "*", ext)))
    if not candidates:
        raise HTTPException(
            status_code=400,
            detail="No images found in data/sample_images or data/train/*/*",
        )
    return Image.open(candidates[0]).convert("RGB")

def _predict(img_np: np.ndarray) -> str:
    if trained.available():
        return str(trained.predict(img_np))
    return str(toy.predict(img_np))

# -------------------- Routes --------------------
@app.get("/", response_class=PlainTextResponse)
def root():
    return "AI Security Trainer API is running. See /docs"

@app.get("/api/levels")
def get_levels():
    return [{"level": i + 1, "tau": LEVELS[i]} for i in range(len(LEVELS))]

@app.post("/api/attack_cv", response_model=AttackCVResponse)
def attack_cv(req: AttackCVRequest):
    # загрузка изображения с безопасным фолбэком
    try:
        img = _load_default_image()
    except HTTPException as e:
        # отдаём аккуратную 400 в Swagger/клиент
        raise e
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Image load error: {e}")

    # подготовка данных
    orig = np.array(img)
    orig_pred = _predict(orig)

    # применяем выбранный шум
    adv = apply_noise(orig, req.noise_type, float(np.clip(req.intensity, 0.0, 1.0)))
    adv_pred = _predict(adv)

    # метрика качества
    p = float(psnr_db(orig, adv))

    # проверка уровня/порога
    level_idx = max(0, min(len(LEVELS) - 1, req.level - 1))
    tau = LEVELS[level_idx]
    success = (orig_pred != adv_pred) and (p >= tau)

    # очки
    delta = int(score_for_level(level_idx, p, success))

    # картинка-ответ (base64 PNG)
    buf = io.BytesIO()
    Image.fromarray(adv).save(buf, format="PNG")
    adv_b64 = base64.b64encode(buf.getvalue()).decode()

    return AttackCVResponse(
        success=bool(success),
        orig_pred=str(orig_pred),
        adv_pred=str(adv_pred),
        psnr=p,
        score_delta=delta,
        tries_left=99,           # в MVP не трекаем по пользователю
        adv_image_b64=adv_b64,
    )
