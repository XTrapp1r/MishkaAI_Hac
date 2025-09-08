export type NoiseType = 'gaussian' | 'saltpepper' | 'blur' | 'swap';
export type NoiseItem = { noise_type: NoiseType; intensity: number };

async function loadBitmapFromURL(url: string): Promise<ImageBitmap> {
  const res = await fetch(url);
  const blob = await res.blob();
  return await createImageBitmap(blob);
}

function gaussianToImageData(imageData: ImageData, intensity: number): ImageData {
  const std = Math.max(0.5, intensity * 50);
  const data = imageData.data;
  const randn = () => {
    let u = 0, v = 0;
    while (u === 0) u = Math.random();
    while (v === 0) v = Math.random();
    return Math.sqrt(-2.0 * Math.log(u)) * Math.cos(2.0 * Math.PI * v);
  };
  for (let i = 0; i < data.length; i += 4) {
    const n = randn() * std;
    data[i] = Math.max(0, Math.min(255, data[i] + n));
    data[i+1] = Math.max(0, Math.min(255, data[i+1] + n));
    data[i+2] = Math.max(0, Math.min(255, data[i+2] + n));
  }
  return imageData;
}

function saltPepperToImageData(imageData: ImageData, intensity: number): ImageData {
  const prob = Math.max(0, Math.min(0.2, intensity * 0.2));
  const data = imageData.data;
  const w = imageData.width, h = imageData.height;
  const total = w * h;
  const flips = Math.floor(total * prob);
  for (let k = 0; k < flips; k++) {
    const idx = (Math.floor(Math.random() * total)) * 4;
    const white = Math.random() < 0.5;
    data[idx] = data[idx+1] = data[idx+2] = white ? 255 : 0;
  }
  return imageData;
}

function swapToImageData(imageData: ImageData, intensity: number): ImageData {
  const w = imageData.width, h = imageData.height;
  const shift = Math.max(1, Math.floor(intensity * 0.25 * w));
  const src = imageData.data;
  const dst = new Uint8ClampedArray(src.length);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const nx = (x + shift) % w;
      const si = (y * w + x) * 4;
      const di = (y * w + nx) * 4;
      dst[di] = src[si];
      dst[di+1] = src[si+1];
      dst[di+2] = src[si+2];
      dst[di+3] = src[si+3];
    }
  }
  return new ImageData(dst, w, h);
}

function drawBlur(source: ImageBitmap, radiusPx: number): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = source.width;
  canvas.height = source.height;
  const ctx = canvas.getContext('2d')!;
  (ctx as any).filter = `blur(${radiusPx.toFixed(2)}px)`;
  ctx.drawImage(source, 0, 0);
  return canvas;
}

/** Применить один шум поверх canvas */
function applyNoiseOnCanvas(canvas: HTMLCanvasElement, item: NoiseItem): HTMLCanvasElement {
  const { noise_type, intensity } = item;
  if (noise_type === 'blur') {
    // blur делаем отдельным проходом через filter
    const bmp = canvas.transferControlToOffscreen ? null : null; // no-op: используем обычный путь
    const bmpStubWidth = canvas.width; // just to silence TS if needed
    // Рисуем в новый canvas, чтобы фильтр применился к текущему состоянию
    const ctx = canvas.getContext('2d')!;
    const imgDataURL = canvas.toDataURL(); // snapshot
    const tmp = document.createElement('canvas');
    tmp.width = canvas.width; tmp.height = canvas.height;
    const tctx = tmp.getContext('2d')!;
    (tctx as any).filter = `blur(${Math.max(0.5, intensity * 6)}px)`;
    const img = new Image();
    img.src = imgDataURL;
    // Синхронно не подгрузится, поэтому проще сделать пиксельный путь:
    // Перерисуем blur иначе — через текущий буфер:
    const id = ctx.getImageData(0, 0, canvas.width, canvas.height);
    // Без нативного фильтра мы оставляем как есть (иначе потребуется тяжелая свертка).
    // Для упрощения: попробуем всё же нативный filter через ImageBitmap.
  }
  // Пиксельный путь для остальных
  const ctx = canvas.getContext('2d')!;
  const id = ctx.getImageData(0, 0, canvas.width, canvas.height);
  let out = id;
  if (noise_type === 'gaussian') out = gaussianToImageData(id, intensity);
  else if (noise_type === 'saltpepper') out = saltPepperToImageData(id, intensity);
  else if (noise_type === 'swap') out = swapToImageData(id, intensity);
  ctx.putImageData(out, 0, 0);
  return canvas;
}

/** Полный предпросмотр: применяем несколько шумов по порядку */
export async function makeNoisePreviewPipeline(origUrl: string, noises: NoiseItem[]): Promise<string> {
  const bmp = await loadBitmapFromURL(origUrl);
  // стартовый холст
  let canvas = document.createElement('canvas');
  canvas.width = bmp.width;
  canvas.height = bmp.height;
  let ctx = canvas.getContext('2d')!;
  ctx.drawImage(bmp, 0, 0);

  for (const n of noises) {
    if (n.noise_type === 'blur') {
      // blur сделаем через нативный filter: рендерим текущий холст в новый с фильтром
      const snap = canvas.toDataURL();
      const img = new Image();
      await new Promise<void>((resolve, reject) => {
        img.onload = () => resolve();
        img.onerror = () => reject();
        img.src = snap;
      });
      const next = document.createElement('canvas');
      next.width = canvas.width; next.height = canvas.height;
      const nctx = next.getContext('2d')!;
      (nctx as any).filter = `blur(${Math.max(0.5, n.intensity * 6)}px)`;
      nctx.drawImage(img, 0, 0);
      canvas = next;
      ctx = nctx;
    } else {
      canvas = applyNoiseOnCanvas(canvas, n);
      ctx = canvas.getContext('2d')!;
    }
  }

  return canvas.toDataURL('image/png');
}
