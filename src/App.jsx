import { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { INITIAL_NOTICES } from './data/mockNotices';
import { apiFetch } from './api/apiClient';
import { fetchNotices } from './api/noticesApi';
import {
  fetchNotifications,
  markAllNotificationsAsRead,
  markNotificationAsRead,
} from './api/notificationsApi';
import { useAuth } from './context/useAuth.js';
import { resolveAuthorizedPage } from './utils/authRoutes';
import {
  createCleanUserAppState,
  shouldClearAppDataOnAuthLoss,
} from './utils/authState';
import AppShell from './components/layout/AppShell';
import DashboardPage from './components/pages/DashboardPage';
import AllNoticesPage from './components/pages/AllNoticesPage';
import UploadNoticePage from './components/pages/UploadNoticePage';
import PreferencesPage from './components/pages/PreferencesPage';
import LoginPage from './components/pages/LoginPage';
import RegisterPage from './components/pages/RegisterPage';
import NoticeDetailModal from './components/ui/NoticeDetailModal';

const DEMO_NOTICES = INITIAL_NOTICES.map((n) => ({ ...n, isDemo: true }));

export default function App() {
  const { authStatus, user, isAuthenticated, isStudent, isAdmin, logout } = useAuth();

  const [authView, setAuthView] = useState('login');
  const [activePage, setActivePage] = useState('dashboard');
  const [notices, setNotices] = useState(DEMO_NOTICES);
  const [selectedNotice, setSelectedNotice] = useState(null);

  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notificationsLoading, setNotificationsLoading] = useState(false);
  const [notificationsError, setNotificationsError] = useState('');
  const [noticeUnavailableMessage, setNoticeUnavailableMessage] = useState('');
  const wasAuthenticatedRef = useRef(false);

  const resetUserAppState = useCallback(() => {
    const cleanState = createCleanUserAppState(DEMO_NOTICES);
    setNotices(cleanState.notices);
    setSelectedNotice(cleanState.selectedNotice);
    setNotifications(cleanState.notifications);
    setUnreadCount(cleanState.unreadCount);
    setNotificationsLoading(cleanState.notificationsLoading);
    setNotificationsError(cleanState.notificationsError);
    setNoticeUnavailableMessage(cleanState.noticeUnavailableMessage);
    setActivePage(cleanState.activePage);
    setAuthView(cleanState.authView);
  }, []);

  useEffect(() => {
    if (isAuthenticated) {
      wasAuthenticatedRef.current = true;
      return;
    }

    if (
      shouldClearAppDataOnAuthLoss(
        wasAuthenticatedRef.current,
        authStatus,
        isAuthenticated
      )
    ) {
      wasAuthenticatedRef.current = false;
      resetUserAppState();
    }
  }, [authStatus, isAuthenticated, resetUserAppState]);

  const loadNotifications = useCallback(async () => {
    if (!isAuthenticated || !isStudent) return;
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
  }, [isAuthenticated, isStudent]);

  useEffect(() => {
    if (!isAuthenticated) {
      return undefined;
    }

    let cancelled = false;
    fetchNotices()
      .then((backendNotices) => {
        if (cancelled) return;
        setNotices([...backendNotices, ...DEMO_NOTICES]);
      })
      .catch(() => {
        // Keep demonstration notices available if backend notices fail to load
      });

    if (isStudent) {
      fetchNotifications({ unreadOnly: false, limit: 50 })
        .then((data) => {
          if (cancelled) return;
          setNotifications(data.notifications || []);
          setUnreadCount(data.unreadCount ?? 0);
        })
        .catch(() => {
          // Handled on manual refresh
        });

      const handleFocus = () => {
        loadNotifications();
      };
      window.addEventListener('focus', handleFocus);
      return () => {
        cancelled = true;
        window.removeEventListener('focus', handleFocus);
      };
    }

    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, isStudent, loadNotifications]);

  const handleLogout = async () => {
    await logout();
    wasAuthenticatedRef.current = false;
    resetUserAppState();
  };

  if (authStatus === 'initializing') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090B] text-zinc-300">
        <div className="flex items-center gap-2.5 text-sm">
          <Loader2 className="h-4 w-4 animate-spin text-[#8B5CF6]" />
          <span>Checking session...</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (authView === 'register') {
      return <RegisterPage onSwitchToLogin={() => setAuthView('login')} />;
    }
    return <LoginPage onSwitchToRegister={() => setAuthView('register')} />;
  }

  const effectivePage = resolveAuthorizedPage(user, activePage);

  const handleUpsertNotice = (savedNotice) => {
    setNotices((prev) => {
      const remaining = prev.filter((n) => n.id !== savedNotice.id);
      return [savedNotice, ...remaining];
    });
    if (isStudent) {
      loadNotifications();
    }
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
        targetNotice = await apiFetch(
          `/api/notices/${encodeURIComponent(notif.noticeId)}`
        );
      } catch {
        targetNotice = null;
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

  const backendNotices = notices.filter((n) => !n.isDemo);

  return (
    <AppShell
      activePage={effectivePage}
      onNavigate={setActivePage}
      noticeCount={notices.length}
      user={user}
      onLogout={handleLogout}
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
      {effectivePage === 'dashboard' && (
        <DashboardPage
          notices={notices}
          onSelectNotice={setSelectedNotice}
          onNavigate={setActivePage}
        />
      )}

      {effectivePage === 'notices' && (
        <AllNoticesPage
          notices={notices}
          onSelectNotice={setSelectedNotice}
        />
      )}

      {effectivePage === 'upload' && isAdmin && (
        <UploadNoticePage
          existingNotices={backendNotices}
          onAddNotice={handleUpsertNotice}
          onNavigate={setActivePage}
        />
      )}

      {effectivePage === 'preferences' && isStudent && <PreferencesPage />}

      <NoticeDetailModal
        notice={selectedNotice}
        onClose={() => setSelectedNotice(null)}
      />
    </AppShell>
  );
}
