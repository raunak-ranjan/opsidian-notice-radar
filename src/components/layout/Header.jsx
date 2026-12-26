import { useEffect, useRef, useState } from 'react';
import { Bell, LogOut, Menu, Plus, Search } from 'lucide-react';
import NotificationCenter from '../ui/NotificationCenter';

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
    subtitle: 'Upload a text-based or scanned PDF for extraction and revision detection.',
  },
  preferences: {
    title: 'Notification Preferences',
    subtitle: 'Customize which campus categories, departments, and keywords trigger alerts.',
  },
};

export default function Header({
  activePage,
  onOpenMobileMenu,
  onNavigate,
  user,
  onLogout,
  notifications = [],
  unreadCount = 0,
  notificationsLoading = false,
  notificationsError = '',
  noticeUnavailableMessage = '',
  onRefreshNotifications,
  onMarkNotificationRead,
  onMarkAllNotificationsRead,
  onSelectNotification,
}) {
  const [notifOpen, setNotifOpen] = useState(false);
  const bellContainerRef = useRef(null);

  const meta = PAGE_TITLES[activePage] || PAGE_TITLES.dashboard;
  const badgeText = unreadCount > 99 ? '99+' : String(unreadCount);
  const isStudent = user?.role === 'student';
  const isAdmin = user?.role === 'admin';

  useEffect(() => {
    if (!notifOpen) return undefined;

    const handleOutsideClick = (e) => {
      if (bellContainerRef.current && !bellContainerRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    };

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setNotifOpen(false);
      }
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [notifOpen]);

  const handleSelectNotif = async (notif) => {
    const opened = await onSelectNotification?.(notif);
    if (opened !== false) {
      setNotifOpen(false);
    }
  };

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

        {/* Notification Bell & Centre (Students only) */}
        {isStudent && (
          <div ref={bellContainerRef} className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((prev) => !prev)}
              aria-label={`Notifications${unreadCount > 0 ? `, ${unreadCount} unread` : ''}`}
              aria-expanded={notifOpen}
              aria-haspopup="dialog"
              className={`relative rounded-lg border p-2 transition ${
                notifOpen
                  ? 'border-[#8B5CF6]/60 bg-[#8B5CF6]/15 text-white'
                  : 'border-[#27272A] bg-[#18181B] text-zinc-300 hover:border-zinc-600 hover:text-white'
              }`}
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span
                  data-testid="unread-badge"
                  className="absolute -right-1.5 -top-1.5 flex min-w-[1.15rem] items-center justify-center rounded-full bg-[#F97316] px-1 py-0.2 font-mono text-[10px] font-bold leading-tight text-white shadow"
                >
                  {badgeText}
                </span>
              )}
            </button>

            <NotificationCenter
              isOpen={notifOpen}
              onClose={() => setNotifOpen(false)}
              notifications={notifications}
              unreadCount={unreadCount}
              isLoading={notificationsLoading}
              error={notificationsError}
              noticeUnavailableMessage={noticeUnavailableMessage}
              onRefresh={onRefreshNotifications}
              onMarkRead={onMarkNotificationRead}
              onMarkAllRead={onMarkAllNotificationsRead}
              onSelectNotification={handleSelectNotif}
            />
          </div>
        )}

        {/* Upload Notice CTA (Admins only) */}
        {isAdmin && activePage !== 'upload' && (
          <button
            type="button"
            onClick={() => onNavigate('upload')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#8B5CF6] px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Upload Notice</span>
          </button>
        )}

        <button
          type="button"
          onClick={onLogout}
          aria-label="Sign out"
          title="Sign out"
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#27272A] bg-[#18181B] px-2.5 py-1.5 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5 text-zinc-400" />
          <span className="hidden sm:inline">Sign Out</span>
        </button>
      </div>
    </header>
  );
}
