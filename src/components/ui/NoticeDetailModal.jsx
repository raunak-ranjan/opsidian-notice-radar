import {
  X,
  CalendarClock,
  Building2,
  FileText,
  GitCompareArrows,
  CheckCircle2,
} from 'lucide-react';
import {
  formatDateTime,
  getCategoryStyles,
  getUrgencyMeta,
} from '../../utils/noticeHelpers';

function ProvenanceTag({ source }) {
  if (!source) return null;
  const labels = {
    extracted: {
      text: 'Extracted',
      cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    },
    inferred: {
      text: 'Inferred',
      cls: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    },
    user_override: {
      text: 'User Override',
      cls: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    },
    not_found: {
      text: 'Uncertain / Not Found',
      cls: 'bg-zinc-800 text-zinc-400 border-[#27272A]',
    },
  };
  const cfg = labels[source] || labels.not_found;
  return (
    <span
      className={`ml-1.5 inline-flex items-center rounded border px-1.5 py-0.2 text-[10px] font-medium ${cfg.cls}`}
    >
      {cfg.text}
    </span>
  );
}

export default function NoticeDetailModal({ notice, onClose }) {
  if (!notice) return null;

  const urgencyMeta = getUrgencyMeta(notice.deadline);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="notice-modal-title"
    >
      <div
        className="animate-fade-in max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#27272A] bg-[#18181B] p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${getCategoryStyles(
                notice.category
              )}`}
            >
              {notice.category}
            </span>
            <ProvenanceTag source={notice.provenance?.category} />
            <span className="font-mono text-xs text-zinc-400">
              {notice.id} · v{notice.version}
            </span>
            {notice.changeDetected && (
              <span className="inline-flex items-center gap-1 rounded-full border border-[#F97316]/40 bg-[#F97316]/15 px-2.5 py-0.5 text-xs font-medium text-[#F97316]">
                <GitCompareArrows className="h-3.5 w-3.5" />
                Revision Detected
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-[#27272A] bg-[#09090B] p-1.5 text-zinc-400 transition hover:border-zinc-600 hover:text-white"
            aria-label="Close notice details"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <h2
          id="notice-modal-title"
          className="mt-4 text-xl font-semibold leading-snug text-white"
        >
          {notice.title}
          <ProvenanceTag source={notice.provenance?.title} />
        </h2>

        {/* Meta Grid */}
        <div className="mt-4 grid grid-cols-1 gap-3 rounded-xl border border-[#27272A] bg-[#09090B] p-4 sm:grid-cols-3">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">
              Department
              <ProvenanceTag source={notice.provenance?.department} />
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-zinc-200">
              <Building2 className="h-3.5 w-3.5 text-[#8B5CF6]" />
              {notice.department}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">
              Deadline
              <ProvenanceTag source={notice.provenance?.deadline} />
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-zinc-200">
              <CalendarClock className="h-3.5 w-3.5 text-[#F97316]" />
              {notice.deadline
                ? `${formatDateTime(notice.deadline)} (${urgencyMeta.label})`
                : 'Missing or uncertain'}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">
              Source File
            </p>
            <p className="mt-1 flex items-center gap-1.5 truncate font-mono text-xs text-zinc-300">
              <FileText className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
              <span className="truncate">{notice.sourceFile}</span>
            </p>
          </div>
        </div>

        {/* Summary */}
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Summary
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-zinc-300">
            {notice.summary}
          </p>
        </div>

        {/* Key Points / Required Student Actions */}
        {notice.keyPoints?.length > 0 && (
          <div className="mt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Required Student Actions & Key Points
            </h3>
            <ul className="mt-2 space-y-2">
              {notice.keyPoints.map((point, index) => (
                <li
                  key={index}
                  className="flex items-start gap-2.5 text-sm text-zinc-300"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#8B5CF6]" />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Original Extracted Text (when processed by PyMuPDF) */}
        {notice.extractedText && (
          <div className="mt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Original Extracted PDF Text
            </h3>
            <pre className="mt-2 max-h-48 overflow-y-auto whitespace-pre-wrap rounded-xl border border-[#27272A] bg-[#09090B] p-3.5 font-mono text-xs leading-relaxed text-zinc-300">
              {notice.extractedText}
            </pre>
          </div>
        )}

        {/* Change Diff Section */}
        {notice.changeDetected && notice.changes?.length > 0 && (
          <div className="mt-6 rounded-xl border border-[#F97316]/30 bg-[#F97316]/5 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#F97316]">
              <GitCompareArrows className="h-4 w-4" />
              <span>Detected Changes vs Previous Version</span>
            </div>
            <div className="mt-3 space-y-3">
              {notice.changes.map((diff, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-[#27272A] bg-[#09090B] p-3 text-xs"
                >
                  <p className="font-medium text-zinc-200">{diff.field}</p>
                  <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <div className="rounded-md bg-red-500/10 px-2.5 py-1.5 text-red-300">
                      <span className="block text-[10px] uppercase tracking-wider text-red-400">
                        Previous
                      </span>
                      {diff.previous}
                    </div>
                    <div className="rounded-md bg-emerald-500/10 px-2.5 py-1.5 text-emerald-300">
                      <span className="block text-[10px] uppercase tracking-wider text-emerald-400">
                        Updated
                      </span>
                      {diff.updated}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
