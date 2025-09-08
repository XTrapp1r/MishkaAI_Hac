type Props = { title: string; src?: string };

export default function ImagePane({ title, src }: Props) {
  return (
    <div className="rounded-2xl border p-3 bg-white/50 shadow-sm min-w-0">
      <div className="text-xs uppercase tracking-wide mb-2">{title}</div>
      <div className="relative aspect-square w-full overflow-hidden rounded-xl flex items-center justify-center bg-neutral-100">
        {src ? (
          <img className="object-contain w-full h-full block" src={src} alt={title} />
        ) : (
          <span className="text-neutral-400">Нет изображения</span>
        )}
      </div>
    </div>
  );
}
