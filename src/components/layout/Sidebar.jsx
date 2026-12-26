import {
  LayoutDashboard,
  FileText,
  UploadCloud,
  SlidersHorizontal,
  Radar,
  X,
  LogOut,
  ShieldCheck,
  GraduationCap,
} from 'lucide-react';
import { canAccessPage } from '../../utils/authRoutes';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'notices', label: 'All Notices', icon: FileText },
  { id: 'upload', label: 'Upload Notice', icon: UploadCloud },
  { id: 'preferences', label: 'Preferences', icon: SlidersHorizontal },
];

export default function Sidebar({
  activePage,
  onNavigate,
  mobileOpen,
  onCloseMobile,
  noticeCount,
  user,
  onLogout,
}) {
  const visibleItems = NAV_ITEMS.filter((item) => canAccessPage(user, item.id));

  const handleSelect = (pageId) => {
    onNavigate(pageId);
    onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-[#27272A] bg-[#09090B] transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-[#27272A] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#8B5CF6]/15 ring-1 ring-[#8B5CF6]/40">
              <Radar className="h-5 w-5 text-[#8B5CF6]" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-white">
                NOTICE RADAR
              </p>
              <p className="text-[11px] font-medium tracking-wider text-zinc-400">
                BY OPSIDIAN
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-[#18181B] hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Primary">
          <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Workspace
          </p>
          {visibleItems.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelect(item.id)}
                className={`group flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 ${
                  isActive
                    ? 'bg-[#8B5CF6]/15 text-white ring-1 ring-[#8B5CF6]/40'
                    : 'text-zinc-400 hover:bg-[#18181B] hover:text-zinc-100'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 transition-colors ${
                      isActive
                        ? 'text-[#8B5CF6]'
                        : 'text-zinc-500 group-hover:text-zinc-300'
                    }`}
                  />
                  {item.label}
                </span>

                {item.id === 'notices' && (
                  <span className="rounded-md bg-[#18181B] px-2 py-0.5 font-mono text-[11px] text-zinc-300 ring-1 ring-[#27272A]">
                    {noticeCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* User Profile & Sign Out */}
        {user && (
          <div className="p-3">
            <div className="rounded-xl border border-[#27272A] bg-[#18181B] p-3.5">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-xs font-semibold text-white">
                  {user.full_name}
                </p>
                <span
                  className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                    user.role === 'admin'
                      ? 'border-[#8B5CF6]/40 bg-[#8B5CF6]/15 text-violet-300'
                      : 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                  }`}
                >
                  {user.role === 'admin' ? (
                    <ShieldCheck className="h-3 w-3" />
                  ) : (
                    <GraduationCap className="h-3 w-3" />
                  )}
                  {user.role === 'admin' ? 'Admin' : 'Student'}
                </span>
              </div>
              <p className="mt-0.5 truncate text-[11px] text-zinc-400">
                {user.email}
              </p>

              <button
                type="button"
                onClick={onLogout}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-1.5 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5 text-zinc-400" />
                <span>Sign Out</span>
              </button>
            </div>
          </div>
        )}
      </aside>
    </>
  );
}
