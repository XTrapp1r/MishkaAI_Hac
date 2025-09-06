# backend/game/feat.py
import numpy as np
from skimage.color import rgb2gray, rgb2hsv
from skimage.transform import resize
from skimage.feature import hog
from sklearn.base import BaseEstimator, TransformerMixin

IMG_SIZE = (160, 160)
HOG_PARAMS = dict(
    orientations=9,
    pixels_per_cell=(8, 8),
    cells_per_block=(2, 2),
    block_norm='L2-Hys',
    feature_vector=True
)
HSV_BINS = 16
EPS = 1e-8

def color_hist_hsv(rgb, bins=HSV_BINS):
    hsv = rgb2hsv(rgb)
    h = hsv[..., 0].ravel()
    s = hsv[..., 1].ravel()
    v = hsv[..., 2].ravel()
    # drop NaN
    h = h[~np.isnan(h)]; s = s[~np.isnan(s)]; v = v[~np.isnan(v)]
    # density=False + ручная нормализация → без деления на 0
    H, _ = np.histogram(h, bins=bins, range=(0, 1), density=False)
    S, _ = np.histogram(s, bins=bins, range=(0, 1), density=False)
    V, _ = np.histogram(v, bins=bins, range=(0, 1), density=False)
    H = H / (H.sum() + EPS); S = S / (S.sum() + EPS); V = V / (V.sum() + EPS)
    out = np.concatenate([H, S, V], axis=0).astype("float32")
    out = np.nan_to_num(out, nan=0.0, posinf=1e6, neginf=-1e6).astype("float32")
    return out

def build_features(rgb, image_size=IMG_SIZE):
    # приведение к RGB (защита от Gray/RGBA)
    if rgb.ndim == 2:
        rgb = np.stack([rgb, rgb, rgb], axis=-1)
    if rgb.shape[-1] == 4:
        rgb = rgb[..., :3]
    rgb = resize(rgb, image_size, anti_aliasing=True, preserve_range=True).astype("float32")
    gray = rgb2gray(rgb)
    hog_feat = hog(gray, **HOG_PARAMS).astype("float32")
    ch = color_hist_hsv(rgb)
    feat = np.concatenate([hog_feat, ch], axis=0)
    feat = np.nan_to_num(feat, nan=0.0, posinf=1e6, neginf=-1e6).astype("float32")
    return feat

class FeatExtractor(BaseEstimator, TransformerMixin):
    def __init__(self, image_size=IMG_SIZE):
        self.image_size = image_size
    def fit(self, X, y=None): 
        return self
    def transform(self, X):
        feats = [build_features(x, self.image_size) for x in X]
        Xf = np.stack(feats).astype("float32")
        Xf = np.nan_to_num(Xf, nan=0.0, posinf=1e6, neginf=-1e6).astype("float32")
        return Xf
