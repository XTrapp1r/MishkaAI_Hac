import argparse, os, joblib
from pathlib import Path
import numpy as np

from skimage.io import imread

from sklearn.svm import LinearSVC
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import classification_report

# ключевое отличие — импорт из МОДУЛЯ:
from game.feat import FeatExtractor, IMG_SIZE

def load_dataset(data_dir: Path, min_hw=20):
    X, y = [], []
    classes = []
    for cls_dir in sorted([p for p in data_dir.iterdir() if p.is_dir()]):
        cls = cls_dir.name
        classes.append(cls)
        for ext in ("*.jpg","*.jpeg","*.png","*.bmp","*.webp"):
            for p in cls_dir.glob(ext):
                try:
                    img = imread(p)
                    if img is None or img.size == 0:
                        continue
                    if img.ndim == 2:
                        h, w = img.shape
                    else:
                        h, w = img.shape[:2]
                    if h < min_hw or w < min_hw:
                        continue
                    X.append(img); y.append(cls)
                except Exception:
                    continue
    return X, np.asarray(y), classes

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_dir", type=str, required=True, help="Путь к data/train")
    ap.add_argument("--model_path", type=str, default="./game/model_cv.pkl")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    Xraw, y, classes = load_dataset(data_dir)
    if len(set(y)) < 2:
        raise SystemExit("Нужно минимум 2 класса в data/train/<class>/*.jpg|*.png")

    Xtr_raw, Xte_raw, ytr, yte = train_test_split(
        Xraw, y, test_size=0.2, random_state=42, stratify=y
    )

    pipe = Pipeline([
        ("fe", FeatExtractor(image_size=IMG_SIZE)),
        ("scaler", StandardScaler(with_mean=False)),
        ("clf", LinearSVC(random_state=42, max_iter=5000))
    ])

    grid = GridSearchCV(
        pipe,
        param_grid={"clf__C": [0.1, 0.5, 1.0, 3.0, 10.0]},
        n_jobs=-1,
        cv=3,
        verbose=1,
        error_score="raise"
    )

    # диагностика
    from game.feat import build_features
    Xdiag = np.stack([build_features(x, IMG_SIZE) for x in Xtr_raw]).astype("float32")
    print("[DIAG] Any NaN:", np.isnan(Xdiag).any(), "| Any Inf:", np.isinf(Xdiag).any(), "| shape:", Xdiag.shape)

    grid.fit(Xtr_raw, ytr)
    print("[BEST]", grid.best_params_)

    ypred = grid.predict(Xte_raw)
    print(classification_report(yte, ypred))

    # сохраняем пайплайн; теперь внутри будет ссылка на game.feat.FeatExtractor
    joblib.dump({"pipeline": grid.best_estimator_, "classes": classes}, args.model_path)
    print(f"[OK] Saved model to {args.model_path}")

if __name__ == "__main__":
    main()
