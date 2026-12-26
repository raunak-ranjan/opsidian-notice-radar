import { useState } from 'react';
import Sidebar from './Sidebar';
import Header from './Header';

export default function AppShell({
  activePage,
  onNavigate,
  noticeCount,
  user,
  onLogout,
  notifications,
  unreadCount,
  notificationsLoading,
  notificationsError,
  noticeUnavailableMessage,
  onRefreshNotifications,
  onMarkNotificationRead,
  onMarkAllNotificationsRead,
  onSelectNotification,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#09090B] text-zinc-100">
      <Sidebar
        activePage={activePage}
        onNavigate={onNavigate}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        noticeCount={noticeCount}
        user={user}
        onLogout={onLogout}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          activePage={activePage}
          onOpenMobileMenu={() => setMobileOpen(true)}
          onNavigate={onNavigate}
          user={user}
          onLogout={onLogout}
          notifications={notifications}
          unreadCount={unreadCount}
          notificationsLoading={notificationsLoading}
          notificationsError={notificationsError}
          noticeUnavailableMessage={noticeUnavailableMessage}
          onRefreshNotifications={onRefreshNotifications}
          onMarkNotificationRead={onMarkNotificationRead}
          onMarkAllNotificationsRead={onMarkAllNotificationsRead}
          onSelectNotification={onSelectNotification}
        />

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
