import type { NoiseItem } from '@/api/attack';

// Те же коэффициенты, что и на бэкенде
const WEIGHTS: Record<NoiseItem['noise_type'], number> = {
  gaussian: 1.0,
  saltpepper: 1.1,
  blur: 0.8,
  swap: 0.6,
};
const E_MAX = 2.5;

export function noiseIndex(noises: NoiseItem[]): number {
  let s = 0;
  for (const n of noises) {
    const w = WEIGHTS[n.noise_type] ?? 1.0;
    const inten = Math.max(0, Math.min(1, n.intensity));
    s += w * Math.pow(inten, 1.2);
  }
  const synergy = 0.15 * Math.max(0, noises.length - 1);
  const e_eff = s * (1 + synergy);
  const e_norm = Math.min(1, e_eff / E_MAX);
  return e_norm; // 0..1
}

export function noiseScore100(noises: NoiseItem[]): number {
  const e = noiseIndex(noises);
  const score = Math.round(100 * (1 - e));
  return Math.max(0, Math.min(100, score));
}
