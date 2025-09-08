import { useEffect, useRef, useState } from 'react';
import { attackCV, getLevels, listImages, fetchImageBlob, type ImageInfo } from '@/api/attack';
import { useGameStore } from '@/store/useGameStore';
import MultiNoiseControls from '@/components/MultiNoiseControls';
import ImagePane from '@/components/ImagePane';
import InfoPanel from '@/components/InfoPanel';
import { makeNoisePreviewPipeline } from '@/lib/noise';

function extractErrorMessage(err: any): string {
  if (err?.response) {
    const s = err.response.status;
    const d = err.response.data;
    const detail = typeof d === 'string' ? d : (d?.detail ?? JSON.stringify(d));
    return `HTTP ${s}: ${detail}`;
  }
  return err?.message ?? String(err);
}

export default function Play() {
  const {
    level, setLevel,
    noises,
    imageId, setImageId,
    loading, setLoading,
    lastResult, setResult, reset
  } = useGameStore();

  const [levels, setLevels] = useState<number[]>([]);
  const [images, setImages] = useState<ImageInfo[]>([]);
  const [origDataUrl, setOrigDataUrl] = useState<string | undefined>();
  const [previewUrl, setPreviewUrl] = useState<string | undefined>();
  const [imgLoading, setImgLoading] = useState<boolean>(false);
  const origUrlRef = useRef<string | null>(null);

  // загрузка уровней и индекса картинок
  useEffect(() => {
    getLevels().then(setLevels).catch(() => setLevels([26, 28, 30, 32, 34]));
    listImages().then(setImages).catch(() => setImages([]));
  }, []);

  // revoke ObjectURL при размонтировании
  useEffect(() => {
    return () => {
      if (origUrlRef.current) {
        URL.revokeObjectURL(origUrlRef.current);
        origUrlRef.current = null;
      }
    };
  }, []);

  // загрузка оригинала
  async function loadOriginal(id: string) {
    setImgLoading(true);
    try {
      const blob = await fetchImageBlob(id);
      const url = URL.createObjectURL(blob);
      if (origUrlRef.current) URL.revokeObjectURL(origUrlRef.current);
      origUrlRef.current = url;
      setOrigDataUrl(url);
    } catch (e: any) {
      setOrigDataUrl(undefined);
      alert('Ошибка загрузки изображения: ' + extractErrorMessage(e));
    } finally {
      setImgLoading(false);
    }
  }

  // предпросмотр суммарного шума
  useEffect(() => {
    let cancelled = false;
    async function runPreview() {
      if (!origDataUrl) { setPreviewUrl(undefined); return; }
      try {
        const url = await makeNoisePreviewPipeline(origDataUrl, noises);
        if (!cancelled) setPreviewUrl(url);
      } catch {
        if (!cancelled) setPreviewUrl(undefined);
      }
    }
    runPreview();
    return () => { cancelled = true; };
  }, [origDataUrl, noises]);

  // случайное изображение
  const onRandomImage = async () => {
    try {
      let pool = images;
      if (!pool.length) { pool = await listImages(); setImages(pool); }
      if (!pool.length) {
        alert('Нет доступных изображений. Положи файлы в assets/images/cats и assets/images/dogs и перезапусти бэкенд.');
        return;
      }
      const idx = Math.floor(Math.random() * pool.length);
      const randomId = pool[idx].image_id;
      setImageId(randomId);
      setResult(undefined);
      setPreviewUrl(undefined);
      await loadOriginal(randomId);
    } catch (e: any) {
      alert('Не удалось получить список изображений: ' + extractErrorMessage(e));
    }
  };

  // атака на сервере
  const onAttack = async () => {
    if (!imageId) {
      alert('Сначала нажми «Случайное фото».');
      return;
    }
    setLoading(true);
    try {
      const res = await attackCV({
        level,
        image_id: imageId,
        noises
      });
      setResult(res);
    } catch (e: any) {
      alert('Не удалось применить атаку: ' + extractErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid gap-6">
      <h1 className="text-2xl font-semibold">Attack: CV Noise</h1>

      {/* КРИТИЧЕСКОЕ: фикс ширины левой панели + min-w-0 у правой части */}
      <div className="grid md:grid-cols-3 gap-6 items-start">
        {/* Левая панель — фиксируем максимальную ширину, чтобы не раздувалась */}
        <div className="rounded-2xl border p-4 bg-white/60 w-full max-w-sm min-w-0">
          <label className="text-sm font-medium">Уровень сложности</label>
          <select
            className="rounded-xl border p-2 mb-4 w-full"
            value={level}
            onChange={(e) => setLevel(parseInt(e.target.value))}
          >
            {(levels.length ? levels : [26, 28, 30, 32, 34]).map((_, idx) => (
              <option key={idx} value={idx + 1}>Уровень {idx + 1}</option>
            ))}
          </select>

          <div className="grid gap-2 mb-4">
            <button
              type="button"
              onClick={onRandomImage}
              className="rounded-xl px-3 py-2 border shadow-sm hover:shadow transition text-sm w-full"
              title="Показать случайное фото"
            >
              🎲 Случайное фото
            </button>
            {imgLoading && <div className="text-xs text-slate-500">Загрузка изображения…</div>}
            {imageId && !imgLoading && (
              <div className="text-xs text-slate-600 break-all">
                Текущее: <b>{imageId}</b>
              </div>
            )}
          </div>

          {/* Контролы шумов — со скроллом и без распирания ширины */}
          <MultiNoiseControls />

          <div className="grid grid-cols-2 gap-2 mt-6">
            <button
              className="rounded-xl py-2 font-medium border shadow-sm hover:shadow transition"
              onClick={onAttack}
              disabled={loading || !imageId}
            >
              {loading ? 'Применение…' : 'Применить атаку'}
            </button>
            <button
              className="rounded-xl py-2 font-medium border hover:bg-black/5 transition"
              onClick={() => { reset(); setPreviewUrl(undefined); }}
              disabled={loading}
            >
              Сброс
            </button>
          </div>
        </div>

        {/* Правая часть — обязательно min-w-0, чтобы не выдавливало */}
        <div className="md:col-span-2 grid md:grid-cols-2 gap-6 min-w-0">
          <ImagePane title="Оригинал" src={origDataUrl} />
          <ImagePane title="Предпросмотр (локально)" src={previewUrl} />
        </div>
      </div>

      <InfoPanel />
    </div>
  );
}
