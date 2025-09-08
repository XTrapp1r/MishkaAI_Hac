import { useGameStore } from '@/store/useGameStore';
import type { NoiseItem } from '@/api/attack';
import { noiseScore100 } from '@/lib/noise_score';
import { useMemo } from 'react';

const ALL_TYPES: NoiseItem['noise_type'][] = ['gaussian', 'saltpepper', 'blur', 'swap'];

export default function MultiNoiseControls() {
  const { noises, setNoises } = useGameStore();

  const addNoise = () => setNoises([...noises, { noise_type: 'gaussian', intensity: 0.2 }]);

  const removeNoise = (idx: number) => {
    const copy = noises.slice();
    copy.splice(idx, 1);
    setNoises(copy.length ? copy : [{ noise_type: 'gaussian', intensity: 0.2 }]);
  };

  const updateNoise = (idx: number, patch: Partial<NoiseItem>) => {
    const copy = noises.slice();
    copy[idx] = { ...copy[idx], ...patch };
    setNoises(copy);
  };

  const move = (idx: number, dir: -1 | 1) => {
    const j = idx + dir;
    if (j < 0 || j >= noises.length) return;
    const copy = noises.slice();
    [copy[idx], copy[j]] = [copy[j], copy[idx]];
    setNoises(copy);
  };

  const previewLabel = useMemo(
    () => noises.map(n => `${n.noise_type}:${n.intensity.toFixed(2)}`).join(' → '),
    [noises]
  );
  const previewScore = useMemo(() => noiseScore100(noises), [noises]);

  return (
    <div className="grid gap-3 min-w-0">
      <div className="flex items-center justify-between gap-2 min-w-0">
        <div className="text-sm font-medium">Каскад шумов (по порядку)</div>
        <div className="text-xs px-2 py-1 rounded bg-black/5 whitespace-nowrap">
          Предварительный балл: <b>{previewScore}</b> / 100
        </div>
      </div>

      {/* Ограничиваем высоту списка и разрешаем вертикальный скролл */}
      <div className="rounded-xl border divide-y max-h-64 overflow-y-auto min-w-0">
        {noises.map((n, idx) => (
          <div key={idx} className="p-3 grid gap-2 min-w-0">
            {/* Верхняя строка — переносим элементы, чтобы не распирали ширину */}
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              <span className="text-xs px-2 py-0.5 rounded bg-black/5 shrink-0">{idx + 1}</span>

              <select
                className="rounded-lg border p-2 w-28 shrink-0"
                value={n.noise_type}
                onChange={(e) =>
                  updateNoise(idx, { noise_type: e.target.value as NoiseItem['noise_type'] })
                }
              >
                {ALL_TYPES.map(t => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>

              <div className="flex gap-1 ml-auto">
                <button
                  className="text-xs px-2 py-1 border rounded hover:bg-black/5 shrink-0"
                  onClick={() => move(idx, -1)}
                  disabled={idx === 0}
                  title="Вверх"
                >
                  ↑
                </button>
                <button
                  className="text-xs px-2 py-1 border rounded hover:bg-black/5 shrink-0"
                  onClick={() => move(idx, 1)}
                  disabled={idx === noises.length - 1}
                  title="Вниз"
                >
                  ↓
                </button>
                <button
                  className="text-xs px-2 py-1 border rounded hover:bg-black/5 shrink-0"
                  onClick={() => removeNoise(idx)}
                  title="Удалить"
                >
                  ✕
                </button>
              </div>
            </div>

            <label className="text-xs text-slate-600 truncate">
              Интенсивность: {n.intensity.toFixed(2)}
            </label>
            <input
              className="w-full"
              type="range"
              min={0}
              max={1}
              step={0.01}
              value={n.intensity}
              onChange={(e) => updateNoise(idx, { intensity: parseFloat(e.target.value) })}
            />
          </div>
        ))}
      </div>

      <div className="flex items-center gap-2 min-w-0">
        <button
          className="rounded-xl px-3 py-2 border shadow-sm hover:shadow transition text-sm shrink-0"
          onClick={addNoise}
        >
          + Добавить шум
        </button>
        <div className="text-xs text-slate-600 truncate min-w-0">
          Порядок: {previewLabel || '—'}
        </div>
      </div>
    </div>
  );
}
