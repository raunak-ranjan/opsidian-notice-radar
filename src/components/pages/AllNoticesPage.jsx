import { useMemo, useState } from 'react';
import { Search, Filter, GitCompareArrows, Info } from 'lucide-react';
import { NOTICE_CATEGORIES } from '../../data/mockNotices';
import NoticeCard from '../ui/NoticeCard';
import { getUrgencyMeta } from '../../utils/noticeHelpers';

export default function AllNoticesPage({ notices, onSelectNotice }) {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [deadlineFilter, setDeadlineFilter] = useState('all');

  const filteredNotices = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    return notices.filter((notice) => {
      if (selectedCategory !== 'All' && notice.category !== selectedCategory) {
        return false;
      }

      if (onlyChanged && !notice.changeDetected) {
        return false;
      }

      if (deadlineFilter !== 'all') {
        const meta = getUrgencyMeta(notice.deadline);
        if (deadlineFilter === 'urgent' && meta.tone !== 'urgent' && meta.tone !== 'soon') {
          return false;
        }
        if (deadlineFilter === 'expired' && meta.tone !== 'expired') {
          return false;
        }
      }

      if (!query) return true;

      return (
        notice.title.toLowerCase().includes(query) ||
        notice.summary.toLowerCase().includes(query) ||
        notice.department.toLowerCase().includes(query) ||
        notice.id.toLowerCase().includes(query)
      );
    });
  }, [notices, searchQuery, selectedCategory, onlyChanged, deadlineFilter]);

  return (
    <div className="animate-fade-in space-y-6">
      {/* Demonstration Data Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#27272A] bg-[#18181B] px-4 py-2.5 text-xs text-zinc-400">
        <span className="flex items-center gap-2">
          <Info className="h-4 w-4 text-[#8B5CF6]" />
          Showing <strong className="text-zinc-200">{filteredNotices.length}</strong> of{' '}
          <strong className="text-zinc-200">{notices.length}</strong> notices (Demonstration Data + Local Uploads)
        </span>
      </div>

      {/* Filter & Search Bar */}
      <div className="rounded-2xl border border-[#27272A] bg-[#18181B] p-4 space-y-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by title, department, notice ID, or summary..."
              className="w-full rounded-xl border border-[#27272A] bg-[#09090B] py-2.5 pl-10 pr-4 text-sm text-white placeholder-zinc-500 transition focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-2 rounded-xl border border-[#27272A] bg-[#09090B] px-3 py-2">
              <Filter className="h-3.5 w-3.5 text-zinc-400" />
              <select
                value={deadlineFilter}
                onChange={(e) => setDeadlineFilter(e.target.value)}
                aria-label="Filter by deadline status"
                className="bg-transparent text-xs font-medium text-zinc-200 focus:outline-none"
              >
                <option value="all" className="bg-[#18181B]">All Deadlines</option>
                <option value="urgent" className="bg-[#18181B]">Due Soon (≤ 7d)</option>
                <option value="expired" className="bg-[#18181B]">Expired</option>
              </select>
            </div>

            <button
              type="button"
              onClick={() => setOnlyChanged((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                onlyChanged
                  ? 'border-[#F97316]/50 bg-[#F97316]/15 text-[#F97316]'
                  : 'border-[#27272A] bg-[#09090B] text-zinc-300 hover:border-zinc-600'
              }`}
            >
              <GitCompareArrows className="h-3.5 w-3.5" />
              <span>Changes Only</span>
            </button>
          </div>
        </div>

        {/* Category Pills */}
        <div className="flex flex-wrap gap-2">
          {NOTICE_CATEGORIES.map((category) => {
            const active = selectedCategory === category;
            return (
              <button
                key={category}
                type="button"
                onClick={() => setSelectedCategory(category)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                  active
                    ? 'border-[#8B5CF6] bg-[#8B5CF6]/20 text-white'
                    : 'border-[#27272A] bg-[#09090B] text-zinc-400 hover:border-zinc-600 hover:text-zinc-200'
                }`}
              >
                {category}
              </button>
            );
          })}
        </div>
      </div>

      {/* Notices Grid */}
      {filteredNotices.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#27272A] bg-[#18181B]/50 p-10 text-center">
          <p className="text-sm font-medium text-zinc-200">
            No notices match your current filters.
          </p>
          <p className="mt-1 text-xs text-zinc-400">
            Try clearing your search query or switching category filters.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filteredNotices.map((notice) => (
            <NoticeCard
              key={notice.id}
              notice={notice}
              onSelect={onSelectNotice}
            />
          ))}
        </div>
      )}
    </div>
  );
}
