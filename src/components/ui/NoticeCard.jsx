import {
  CalendarClock,
  GitCompareArrows,
  Building2,
  ArrowUpRight,
} from 'lucide-react';
import {
  formatDate,
  getCategoryStyles,
  getUrgencyMeta,
} from '../../utils/noticeHelpers';

export default function NoticeCard({ notice, onSelect }) {
  const urgencyMeta = getUrgencyMeta(notice.deadline);

  const urgencyBadgeStyles = {
    urgent: 'bg-[#F97316]/15 text-[#F97316] border-[#F97316]/35',
    soon: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    normal: 'bg-zinc-800 text-zinc-300 border-[#27272A]',
    expired: 'bg-red-500/15 text-red-300 border-red-500/30',
    invalid: 'bg-red-500/10 text-red-300 border-red-500/25',
    neutral: 'bg-zinc-800 text-zinc-400 border-[#27272A]',
  };

  return (
    <article
      onClick={() => onSelect?.(notice)}
      className="group flex cursor-pointer flex-col justify-between rounded-2xl border border-[#27272A] bg-[#18181B] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#8B5CF6]/50 hover:shadow-lg hover:shadow-black/30"
    >
      <div>
        {/* Top Metadata Row */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${getCategoryStyles(
                notice.category
              )}`}
            >
              {notice.category}
            </span>

            {notice.changeDetected && (
              <span className="inline-flex items-center gap-1 rounded-full border border-[#F97316]/40 bg-[#F97316]/15 px-2.5 py-0.5 text-[11px] font-medium text-[#F97316]">
                <GitCompareArrows className="h-3 w-3" />
                Updated v{notice.version}
              </span>
            )}

            {notice.extractionMethod === 'ocr' && (
              <span className="inline-flex items-center rounded-full border border-sky-500/35 bg-sky-500/15 px-2 py-0.5 text-[11px] font-medium text-sky-300">
                OCR
              </span>
            )}
          </div>

          <span className="font-mono text-[11px] text-zinc-500">
            {notice.id}
          </span>
        </div>

        {/* Title & Summary */}
        <h3 className="mt-3.5 text-base font-semibold leading-snug text-white transition-colors group-hover:text-[#8B5CF6]">
          {notice.title}
        </h3>

        <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-zinc-400">
          {notice.summary}
        </p>

        {/* Change Highlight Banner */}
        {notice.changeDetected && notice.changeSummary && (
          <div className="mt-3 rounded-xl border border-[#F97316]/25 bg-[#F97316]/10 px-3 py-2 text-xs text-orange-200">
            <span className="font-semibold text-[#F97316]">Change detected: </span>
            {notice.changeSummary}
          </div>
        )}
      </div>

      {/* Footer Meta */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#27272A] pt-3.5 text-xs">
        <div className="flex items-center gap-1.5 text-zinc-400">
          <Building2 className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
          <span className="truncate max-w-[180px]">{notice.department}</span>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-0.5 font-mono text-[11px] ${
              urgencyBadgeStyles[urgencyMeta.tone]
            }`}
            title={`Deadline: ${formatDate(notice.deadline)}`}
          >
            <CalendarClock className="h-3 w-3" />
            {urgencyMeta.label}
          </span>

          <ArrowUpRight className="h-4 w-4 text-zinc-500 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[#8B5CF6]" />
        </div>
      </div>
    </article>
  );
}
