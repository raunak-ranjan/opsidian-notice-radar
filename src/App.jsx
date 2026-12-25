import { useCallback, useEffect, useState } from 'react';
import { INITIAL_NOTICES } from './data/mockNotices';
import { fetchNotices } from './api/noticesApi';
import {
  fetchNotifications,
  markAllNotificationsAsRead,
  markNotificationAsRead,
} from './api/notificationsApi';
import AppShell from './components/layout/AppShell';
import DashboardPage from './components/pages/DashboardPage';
import AllNoticesPage from './components/pages/AllNoticesPage';
import UploadNoticePage from './components/pages/UploadNoticePage';
import PreferencesPage from './components/pages/PreferencesPage';
import NoticeDetailModal from './components/ui/NoticeDetailModal';

const DEMO_NOTICES = INITIAL_NOTICES.map((n) => ({ ...n, isDemo: true }));

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [notices, setNotices] = useState(DEMO_NOTICES);
  const [selectedNotice, setSelectedNotice] = useState(null);

  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notificationsLoading, setNotificationsLoading] = useState(false);
  const [notificationsError, setNotificationsError] = useState('');
  const [noticeUnavailableMessage, setNoticeUnavailableMessage] = useState('');

  const loadNotifications = useCallback(async () => {
    setNotificationsLoading(true);
    setNotificationsError('');
    try {
      const data = await fetchNotifications({ unreadOnly: false, limit: 50 });
      setNotifications(data.notifications || []);
      setUnreadCount(data.unreadCount ?? 0);
    } catch (err) {
      setNotificationsError(err?.message || 'Failed to load notifications.');
    } finally {
      setNotificationsLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchNotices()
      .then((backendNotices) => {
        if (cancelled) return;
        setNotices([...backendNotices, ...DEMO_NOTICES]);
      })
      .catch(() => {
        // Keep demonstration notices available if local backend is not started yet
      });

    fetchNotifications({ unreadOnly: false, limit: 50 })
      .then((data) => {
        if (cancelled) return;
        setNotifications(data.notifications || []);
        setUnreadCount(data.unreadCount ?? 0);
      })
      .catch(() => {
        // Keep initial empty notifications if local backend is not started yet
      });

    const handleFocus = () => {
      fetchNotifications({ unreadOnly: false, limit: 50 })
      .then((data) => {
        if (cancelled) return;
        setNotifications(data.notifications || []);
        setUnreadCount(data.unreadCount ?? 0);
      })
      .catch(() => {
        // Keep initial empty notifications if local backend is not started yet
      });
    };
    window.addEventListener('focus', handleFocus);

    return () => {
      cancelled = true;
      window.removeEventListener('focus', handleFocus);
    };
  }, [loadNotifications]);

  const handleUpsertNotice = (savedNotice) => {
    setNotices((prev) => {
      const remaining = prev.filter((n) => n.id !== savedNotice.id);
      return [savedNotice, ...remaining];
    });
    loadNotifications();
  };

  const handleMarkNotificationRead = async (notificationId) => {
    try {
      await markNotificationAsRead(notificationId);
      setNotifications((prev) =>
        prev.map((n) =>
          n.id === notificationId ? { ...n, isRead: true } : n
        )
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch {
      loadNotifications();
    }
  };

  const handleMarkAllNotificationsRead = async () => {
    try {
      await markAllNotificationsAsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, isRead: true })));
      setUnreadCount(0);
    } catch {
      loadNotifications();
    }
  };

  const handleSelectNotification = async (notif) => {
    setNoticeUnavailableMessage('');
    if (!notif.isRead) {
      handleMarkNotificationRead(notif.id);
    }

    let targetNotice = notices.find((n) => n.id === notif.noticeId);
    if (!targetNotice) {
      try {
        const resp = await fetch(
          `/api/notices/${encodeURIComponent(notif.noticeId)}`
        );
        if (resp.ok) {
          targetNotice = await resp.json();
        }
      } catch {
        // Handled below
      }
    }

    if (!targetNotice) {
      setNoticeUnavailableMessage(
        `Notice ${notif.noticeId} is no longer available (it may have been deleted).`
      );
      return false;
    }

    setActivePage('notices');
    setSelectedNotice(targetNotice);
    return true;
  };

  const changedCount = notices.filter((n) => n.changeDetected).length;
  const backendNotices = notices.filter((n) => !n.isDemo);

  return (
    <AppShell
      activePage={activePage}
      onNavigate={setActivePage}
      noticeCount={notices.length}
      changedCount={changedCount}
      notifications={notifications}
      unreadCount={unreadCount}
      notificationsLoading={notificationsLoading}
      notificationsError={notificationsError}
      noticeUnavailableMessage={noticeUnavailableMessage}
      onRefreshNotifications={loadNotifications}
      onMarkNotificationRead={handleMarkNotificationRead}
      onMarkAllNotificationsRead={handleMarkAllNotificationsRead}
      onSelectNotification={handleSelectNotification}
    >
      {activePage === 'dashboard' && (
        <DashboardPage
          notices={notices}
          onSelectNotice={setSelectedNotice}
          onNavigate={setActivePage}
        />
      )}

      {activePage === 'notices' && (
        <AllNoticesPage
          notices={notices}
          onSelectNotice={setSelectedNotice}
        />
      )}

      {activePage === 'upload' && (
        <UploadNoticePage
          existingNotices={backendNotices}
          onAddNotice={handleUpsertNotice}
          onNavigate={setActivePage}
        />
      )}

      {activePage === 'preferences' && <PreferencesPage />}

      <NoticeDetailModal
        notice={selectedNotice}
        onClose={() => setSelectedNotice(null)}
      />
    </AppShell>
  );
}
