import os
import numpy as np
import joblib

# ---------------------- Уровни сложности ----------------------
LEVELS = [26.0, 28.0, 30.0, 32.0, 34.0]

# ---------------------- Метрики качества ----------------------
def mse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))

def psnr_db(a: np.ndarray, b: np.ndarray) -> float:
    m = mse(a, b)
    if m == 0:
        return 99.0
    PIXEL_MAX = 255.0
    return 10.0 * np.log10((PIXEL_MAX ** 2) / m)

# ---------------------- Утилиты ----------------------
def to_uint8(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0, 255).astype(np.uint8)

# ---------------------- Типы шума ----------------------
def gaussian_noise(img: np.ndarray, intensity: float) -> np.ndarray:
    """Гауссов шум. intensity ~ [0..1]."""
    sigma = max(1e-6, float(intensity)) * 30.0
    noise = np.random.normal(0, sigma, img.shape)
    return to_uint8(img.astype(np.float32) + noise)

def saltpepper(img: np.ndarray, intensity: float) -> np.ndarray:
    """Соль/перец — случайные белые/чёрные пиксели."""
    out = img.copy()
    n = int(max(0.0, float(intensity)) * img.shape[0] * img.shape[1] * 0.2)
    if n <= 0:
        return out
    ys = np.random.randint(0, img.shape[0], n)
    xs = np.random.randint(0, img.shape[1], n)
    vals = np.random.randint(0, 2, n) * 255
    out[ys, xs] = np.stack([vals, vals, vals], axis=-1)
    return out

def blur3(img: np.ndarray, intensity: float) -> np.ndarray:
    """Простой бокс-блюр (свёртка усреднением)."""
    k = 1 + int(2 * max(1, int(3 * float(intensity))))
    k = k if k % 2 == 1 else k + 1
    pad = k // 2
    kernel = np.ones((k, k, 1), dtype=np.float32) / (k * k)

    padded = np.pad(img.astype(np.float32), ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    h, w, _ = img.shape
    out = np.zeros_like(img, dtype=np.float32)
    for y in range(h):
        y0, y1 = y, y + k
        for x in range(w):
            x0, x1 = x, x + k
            patch = padded[y0:y1, x0:x1, :]
            out[y, x] = np.sum(patch * kernel, axis=(0, 1))
    return to_uint8(out)

def swap_patches(img: np.ndarray, intensity: float) -> np.ndarray:
    """Меняем местами две случайные квадратные области."""
    out = img.copy()
    h, w, _ = out.shape
    size = max(4, int(min(h, w) * (0.05 + 0.2 * float(intensity))))
    if size >= h or size >= w:
        return out
    y1 = np.random.randint(0, h - size)
    x1 = np.random.randint(0, w - size)
    y2 = np.random.randint(0, h - size)
    x2 = np.random.randint(0, w - size)
    patch1 = out[y1:y1 + size, x1:x1 + size].copy()
    patch2 = out[y2:y2 + size, x2:x2 + size].copy()
    out[y1:y1 + size, x1:x1 + size] = patch2
    out[y2:y2 + size, x2:x2 + size] = patch1
    return out

NOISES = {
    "gaussian": gaussian_noise,
    "saltpepper": saltpepper,
    "blur": blur3,
    "swap": swap_patches,
}

def apply_noise(img: np.ndarray, noise_type: str, intensity: float) -> np.ndarray:
    f = NOISES.get(noise_type, gaussian_noise)
    return f(img, float(np.clip(intensity, 0.0, 1.0)))

# ---------------------- Бейзлайн-классификатор (toy) ----------------------
class ToyCV:
    """
    Очень простой классификатор: яркость + немного контраста.
    Возвращает два класса: 'BRIGHT' / 'DARK'. Нужен как fallback.
    """
    def predict(self, img: np.ndarray) -> str:
        gray = (0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2])
        mean = float(np.mean(gray))
        std = float(np.std(gray))
        score = mean + 0.1 * std
        return "BRIGHT" if score >= 128.0 else "DARK"

# ---------------------- Загрузка обученной модели ----------------------
MODEL_PATH = os.environ.get(
    "MODEL_PATH",
    os.path.join(os.path.dirname(__file__), "model_cv.pkl")
)

class TrainedCV:
    """
    Обёртка над sklearn Pipeline, сохранённым в joblib.
    ВАЖНО: Pipeline уже содержит game.feat.FeatExtractor,
    поэтому в predict передаём список СЫРЫХ изображений [img].
    """
    def __init__(self):
        self.model = None
        if os.path.exists(MODEL_PATH):
            try:
                obj = joblib.load(MODEL_PATH)
                self.model = obj.get("pipeline", obj)
                print("[INFO] Loaded trained model from", MODEL_PATH)
            except Exception as e:
                print(f"[WARN] Failed to load model: {e}")
        else:
            print("[INFO] No trained model found at", MODEL_PATH)

    def available(self) -> bool:
        return self.model is not None

    def predict(self, img: np.ndarray) -> str:
        if self.model is None:
            raise RuntimeError("Model not loaded")
        pred = self.model.predict([img])
        return str(pred[0])

# ---------------------- Начисление очков ----------------------
def score_for_level(level_idx: int, psnr: float, success: bool) -> int:
    """
    Простая формула: очки только при успехе.
    База растёт с уровнем, бонус — за превышение порога PSNR.
    """
    if not success:
        return 0
    base = 100 * (level_idx + 1)
    tau = LEVELS[level_idx]
    delta = psnr - tau
    return int(max(0, round(base * (delta / 1.0))))
