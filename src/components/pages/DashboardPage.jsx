import {
  FileText,
  CalendarClock,
  GitCompareArrows,
  Layers,
  AlertTriangle,
  ArrowRight,
  Info,
} from 'lucide-react';
import StatsCard from '../ui/StatsCard';
import NoticeCard from '../ui/NoticeCard';
import {
  formatDate,
  getUrgencyMeta,
  isValidDate,
} from '../../utils/noticeHelpers';

export default function DashboardPage({ notices, onSelectNotice, onNavigate }) {
  const totalNotices = notices.length;

  const upcomingDeadlines = notices
    .filter((notice) => {
      if (!isValidDate(notice.deadline)) return false;
      const meta = getUrgencyMeta(notice.deadline);
      return meta.daysLeft !== null && meta.daysLeft >= 0;
    })
    .sort((a, b) => new Date(a.deadline) - new Date(b.deadline));

  const urgentCount = upcomingDeadlines.filter((notice) => {
    const meta = getUrgencyMeta(notice.deadline);
    return meta.daysLeft <= 7;
  }).length;

  const changedNotices = notices.filter((n) => n.changeDetected);
  const departmentsCount = new Set(notices.map((n) => n.department)).size;
  const recentNotices = notices.slice(0, 4);

  return (
    <div className="animate-fade-in space-y-6">
      {/* Demonstration Data Notice */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#27272A] bg-[#18181B] px-4 py-3 text-xs text-zinc-300">
        <div className="flex items-center gap-2.5">
          <Info className="h-4 w-4 shrink-0 text-[#8B5CF6]" />
          <span>
            <strong className="font-semibold text-white">Demonstration Data:</strong>{' '}
            Sample notices and statistics below are preloaded in local browser state.
          </span>
        </div>
        <span className="rounded-md border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-zinc-400">
          Team OPSIDIAN · AWS CodeQuest
        </span>
      </div>

      {/* KPI Stats Grid */}
      <section aria-label="Dashboard statistics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatsCard
          title="Total Notices (Demo)"
          value={totalNotices}
          subtitle="Active circulars in local workspace"
          icon={FileText}
          accent="violet"
        />
        <StatsCard
          title="Deadlines ≤ 7 Days"
          value={urgentCount}
          subtitle={`${upcomingDeadlines.length} total upcoming deadlines`}
          icon={CalendarClock}
          accent="orange"
        />
        <StatsCard
          title="Changes Detected"
          value={changedNotices.length}
          subtitle="Notices with tracked version updates"
          icon={GitCompareArrows}
          accent="orange"
        />
        <StatsCard
          title="Departments"
          value={departmentsCount}
          subtitle="Issuing campus bodies & cells"
          icon={Layers}
          accent="violet"
        />
      </section>

      {/* Main Content Split */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recent Notices Feed */}
        <section className="space-y-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-white">
                Recent Notices
              </h2>
              <p className="text-xs text-zinc-400">
                Click any card to inspect extracted metadata and revision diffs.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('notices')}
              className="inline-flex items-center gap-1 text-xs font-medium text-[#8B5CF6] transition hover:text-violet-300"
            >
              <span>View all</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {recentNotices.map((notice) => (
              <NoticeCard
                key={notice.id}
                notice={notice}
                onSelect={onSelectNotice}
              />
            ))}
          </div>
        </section>

        {/* Upcoming Deadlines & Revision Alerts */}
        <aside className="space-y-4">
          <div className="rounded-2xl border border-[#27272A] bg-[#18181B] p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                Upcoming Deadlines
              </h2>
              <CalendarClock className="h-4 w-4 text-[#F97316]" />
            </div>

            <div className="mt-4 space-y-3">
              {upcomingDeadlines.length === 0 ? (
                <p className="text-xs text-zinc-400">
                  No upcoming valid deadlines found.
                </p>
              ) : (
                upcomingDeadlines.slice(0, 5).map((notice) => {
                  const meta = getUrgencyMeta(notice.deadline);
                  return (
                    <button
                      key={notice.id}
                      type="button"
                      onClick={() => onSelectNotice(notice)}
                      className="flex w-full items-start justify-between gap-3 rounded-xl border border-[#27272A] bg-[#09090B] p-3 text-left transition hover:border-zinc-700"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-zinc-100">
                          {notice.title}
                        </p>
                        <p className="mt-1 text-[11px] text-zinc-400">
                          {formatDate(notice.deadline)} · {notice.category}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 rounded-md px-2 py-0.5 font-mono text-[11px] ${
                          meta.tone === 'urgent'
                            ? 'bg-[#F97316]/15 text-[#F97316]'
                            : 'bg-zinc-800 text-zinc-300'
                        }`}
                      >
                        {meta.label}
                      </span>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-[#27272A] bg-[#18181B] p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                Revision Alerts
              </h2>
              <AlertTriangle className="h-4 w-4 text-[#F97316]" />
            </div>

            <div className="mt-4 space-y-3">
              {changedNotices.length === 0 ? (
                <p className="text-xs text-zinc-400">
                  No notice revisions detected yet.
                </p>
              ) : (
                changedNotices.map((notice) => (
                  <button
                    key={notice.id}
                    type="button"
                    onClick={() => onSelectNotice(notice)}
                    className="w-full rounded-xl border border-[#F97316]/25 bg-[#F97316]/5 p-3 text-left transition hover:border-[#F97316]/50"
                  >
                    <p className="text-xs font-medium text-white">
                      {notice.title}
                    </p>
                    <p className="mt-1 text-[11px] leading-relaxed text-orange-200/80">
                      {notice.changeSummary}
                    </p>
                  </button>
                ))
              )}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
