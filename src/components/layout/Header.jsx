import { Menu, Plus, Search } from 'lucide-react';

const PAGE_TITLES = {
  dashboard: {
    title: 'Campus Intelligence Dashboard',
    subtitle: 'Monitor extracted deadlines, categorized circulars, and revision alerts.',
  },
  notices: {
    title: 'All Campus Notices',
    subtitle: 'Browse, filter, and inspect parsed notice metadata and version diffs.',
  },
  upload: {
    title: 'Upload Notice',
    subtitle: 'Stage a campus circular in local demo mode for instant preview.',
  },
};

export default function Header({
  activePage,
  onOpenMobileMenu,
  onNavigate,
}) {
  const meta = PAGE_TITLES[activePage] || PAGE_TITLES.dashboard;

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#27272A] bg-[#09090B]/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="rounded-lg border border-[#27272A] bg-[#18181B] p-2 text-zinc-300 hover:border-zinc-600 hover:text-white lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div>
          <h1 className="text-base font-semibold tracking-tight text-white sm:text-lg">
            {meta.title}
          </h1>
          <p className="hidden text-xs text-zinc-400 sm:block">
            {meta.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {activePage !== 'notices' && (
          <button
            type="button"
            onClick={() => onNavigate('notices')}
            className="hidden items-center gap-2 rounded-lg border border-[#27272A] bg-[#18181B] px-3 py-1.5 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white sm:inline-flex"
          >
            <Search className="h-3.5 w-3.5 text-zinc-400" />
            Search Notices
          </button>
        )}

        {activePage !== 'upload' && (
          <button
            type="button"
            onClick={() => onNavigate('upload')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#8B5CF6] px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Upload Notice</span>
          </button>
        )}
      </div>
    </header>
  );
}
