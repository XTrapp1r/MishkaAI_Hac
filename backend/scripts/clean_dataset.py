import os, sys
from pathlib import Path
from skimage.io import imread

root = Path(r"C:/Users/Admin/Desktop/HAC/data/train")  # поправь путь при необходимости
bad = []

for cls in root.iterdir():
    if not cls.is_dir(): 
        continue
    for p in cls.rglob("*.*"):
        try:
            img = imread(p)
            # минимальная проверка на валидность
            if img is None or img.size == 0:
                bad.append(p)
                continue
            h, w = img.shape[:2]
            if h < 20 or w < 20:  # слишком мелкие/битые
                bad.append(p)
        except Exception as e:
            bad.append(p)

print(f"Found {len(bad)} broken/suspicious files")
for p in bad:
    try:
        p.unlink()
        print("removed:", p)
    except Exception as e:
        print("fail remove:", p, e)
