import { useGameStore } from '@/store/useGameStore';

export default function InfoPanel() {
  const { lastResult } = useGameStore();
  if (!lastResult) return null;

  return (
    <div className="rounded-2xl border p-4 bg-white/60 grid gap-2">
      <div className="text-sm">
        Истинная метка: <b>{lastResult.true_label}</b>
      </div>
      <div className="text-sm">
        Предсказание: <b>{lastResult.orig_pred}</b> → <b>{lastResult.adv_pred}</b>
      </div>
      <div className="text-sm">PSNR: <b>{lastResult.psnr.toFixed(2)} dB</b></div>
      <div className="text-sm">Баллы за шум (сервер): <b>{lastResult.noise_score}</b> / 100</div>
      <div className="text-sm">Δ очков: <b>{lastResult.score_delta >= 0 ? `+${lastResult.score_delta}` : lastResult.score_delta}</b></div>
      <div className={`inline-block mt-1 text-xs px-2 py-1 rounded ${lastResult.success ? 'bg-emerald-100 text-emerald-700' : 'bg-neutral-100 text-neutral-700'}`}>
        {lastResult.success ? 'AI не понимает' : 'Атака недостаточна'}
      </div>
    </div>
  );
}
