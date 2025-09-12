import React, { useMemo, useRef, useState } from "react";
import type { StickerItem } from "@/api/attack";

type Props = {
  imageUrl?: string;
  stickers: StickerItem[];
  onChange: (next: StickerItem[]) => void;
};

const STICKER_EMOJI: Record<StickerItem["sticker_type"], string> = {
  cat: "🐱",
  dog: "🐶",
};

export default function StickerBoard({ imageUrl, stickers, onChange }: Props) {
  const boxRef = useRef<HTMLDivElement | null>(null);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [dragOffset, setDragOffset] = useState<[number, number] | null>(null);

  const addSticker = (type: StickerItem["sticker_type"]) => {
    const next = [
      ...stickers,
      { sticker_type: type, x: 0.5, y: 0.5, scale: 0.25, opacity: 1, rotation: 0 },
    ];
    onChange(next);
  };

  const removeSticker = (idx: number) => {
    const copy = stickers.slice();
    copy.splice(idx, 1);
    onChange(copy);
  };

  const onPointerDown = (e: React.PointerEvent, idx: number) => {
    if (!boxRef.current) return;
    const rect = boxRef.current.getBoundingClientRect();
    const st = stickers[idx];
    const cx = st.x * rect.width;
    const cy = st.y * rect.height;
    setDragIdx(idx);
    setDragOffset([e.clientX - rect.left - cx, e.clientY - rect.top - cy]);
    (e.target as Element).setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent) => {
    if (dragIdx === null || !boxRef.current || !dragOffset) return;
    const rect = boxRef.current.getBoundingClientRect();
    const [dx, dy] = dragOffset;
    const x = (e.clientX - rect.left - dx) / rect.width;
    const y = (e.clientY - rect.top - dy) / rect.height;
    const copy = stickers.slice();
    copy[dragIdx] = { ...copy[dragIdx], x: clamp01(x), y: clamp01(y) };
    onChange(copy);
  };

  const onPointerUp = (e: React.PointerEvent) => {
    if (dragIdx !== null) {
      setDragIdx(null);
      setDragOffset(null);
      (e.target as Element).releasePointerCapture(e.pointerId);
    }
  };

  const content = useMemo(() => {
    return (
      <div
        ref={boxRef}
        className="relative w-full aspect-square overflow-hidden rounded-xl bg-neutral-100 border"
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        {imageUrl ? (
          <img src={imageUrl} className="object-contain w-full h-full absolute inset-0" />
        ) : (
          <div className="w-full h-full grid place-items-center text-neutral-400">Нет изображения</div>
        )}

        {stickers.map((s, idx) => (
          <div
            key={idx}
            className="absolute select-none cursor-grab active:cursor-grabbing will-change-transform"
            style={{
              left: `${s.x * 100}%`,
              top: `${s.y * 100}%`,
              transform: `translate(-50%, -50%) rotate(${s.rotation}deg) scale(${s.scale})`,
              opacity: s.opacity,
            }}
            onPointerDown={(e) => onPointerDown(e, idx)}
            title={`${s.sticker_type}`}
          >
            <div className="text-6xl drop-shadow">{STICKER_EMOJI[s.sticker_type]}</div>
            <div className="mt-1 flex justify-center gap-1">
              <button
                className="text-[10px] px-1 py-0.5 rounded border bg-white/80"
                onClick={(ev) => { ev.stopPropagation(); tweak(idx, "scale", 0.05); }}
                title="Больше"
              >＋</button>
              <button
                className="text-[10px] px-1 py-0.5 rounded border bg-white/80"
                onClick={(ev) => { ev.stopPropagation(); tweak(idx, "scale", -0.05); }}
                title="Меньше"
              >－</button>
              <button
                className="text-[10px] px-1 py-0.5 rounded border bg-white/80"
                onClick={(ev) => { ev.stopPropagation(); tweak(idx, "rotation", 15); }}
                title="Повернуть ↻"
              >↻</button>
              <button
                className="text-[10px] px-1 py-0.5 rounded border bg-white/80"
                onClick={(ev) => { ev.stopPropagation(); tweak(idx, "rotation", -15); }}
                title="Повернуть ↺"
              >↺</button>
              <button
                className="text-[10px] px-1 py-0.5 rounded border bg-white/80"
                onClick={(ev) => { ev.stopPropagation(); removeSticker(idx); }}
                title="Удалить"
              >✕</button>
            </div>
          </div>
        ))}
      </div>
    );
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [imageUrl, stickers]);

  const tweak = (idx: number, key: "scale" | "rotation", delta: number) => {
    const copy = stickers.slice();
    if (key === "scale") {
      copy[idx] = { ...copy[idx], scale: clamp(copy[idx].scale + delta, 0.05, 1.5) };
    } else {
      copy[idx] = { ...copy[idx], rotation: (copy[idx].rotation + delta) % 360 };
    }
    onChange(copy);
  };

  return (
    <div className="grid gap-2">
      <div className="flex gap-2">
        <button className="rounded-xl px-3 py-2 border shadow-sm hover:shadow"
                onClick={() => addSticker("cat")}>Добавить стикер 🐱</button>
        <button className="rounded-xl px-3 py-2 border shadow-sm hover:shadow"
                onClick={() => addSticker("dog")}>Добавить стикер 🐶</button>
      </div>
      {content}
      <div className="text-xs text-slate-500">Подсказка: перетащи стикер мышкой/пальцем, кнопками меняй размер и поворот.</div>
    </div>
  );
}

function clamp01(v: number) { return Math.max(0, Math.min(1, v)); }
function clamp(v: number, a: number, b: number) { return Math.max(a, Math.min(b, v)); }
