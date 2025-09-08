import { useGameStore } from '@/store/useGameStore';

export default function NoiseControls() {
  const { noiseType, setNoiseType, intensity, setIntensity } = useGameStore();
  return (
    <div className="grid gap-3">
      <label className="text-sm font-medium">Тип шума</label>
      <select className="rounded-xl border p-2" value={noiseType} onChange={(e) => setNoiseType(e.target.value as any)}>
        <option value="gaussian">Gaussian</option>
        <option value="saltpepper">Salt &amp; Pepper</option>
        <option value="blur">Blur</option>
        <option value="swap">Pixel Swap</option>
      </select>
      <label className="text-sm font-medium mt-4">Интенсивность: {intensity.toFixed(2)}</label>
      <input type="range" min={0} max={1} step={0.01} value={intensity} onChange={(e) => setIntensity(parseFloat(e.target.value))} />
    </div>
  );
}