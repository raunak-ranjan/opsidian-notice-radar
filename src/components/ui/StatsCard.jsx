export default function StatsCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = 'violet',
}) {
  const accentClasses =
    accent === 'orange'
      ? 'bg-[#F97316]/15 text-[#F97316] ring-[#F97316]/30'
      : 'bg-[#8B5CF6]/15 text-[#8B5CF6] ring-[#8B5CF6]/30';

  return (
    <div className="group rounded-2xl border border-[#27272A] bg-[#18181B] p-5 transition-all duration-200 hover:border-zinc-700 hover:bg-[#1C1C20]">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-zinc-400">
            {title}
          </p>
          <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-white sm:text-3xl">
            {value}
          </p>
        </div>

        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ring-1 transition-transform duration-200 group-hover:scale-105 ${accentClasses}`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>

      {subtitle && (
        <p className="mt-3 text-xs text-zinc-400">{subtitle}</p>
      )}
    </div>
  );
}
