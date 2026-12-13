import { useEffect, useState } from 'react';
import { INITIAL_NOTICES } from './data/mockNotices';
import { fetchNotices } from './api/noticesApi';
import AppShell from './components/layout/AppShell';
import DashboardPage from './components/pages/DashboardPage';
import AllNoticesPage from './components/pages/AllNoticesPage';
import UploadNoticePage from './components/pages/UploadNoticePage';
import NoticeDetailModal from './components/ui/NoticeDetailModal';

const DEMO_NOTICES = INITIAL_NOTICES.map((n) => ({ ...n, isDemo: true }));

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [notices, setNotices] = useState(DEMO_NOTICES);
  const [selectedNotice, setSelectedNotice] = useState(null);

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
    return () => {
      cancelled = true;
    };
  }, []);

  const handleUpsertNotice = (savedNotice) => {
    setNotices((prev) => {
      const remaining = prev.filter((n) => n.id !== savedNotice.id);
      return [savedNotice, ...remaining];
    });
  };

  const changedCount = notices.filter((n) => n.changeDetected).length;
  const backendNotices = notices.filter((n) => !n.isDemo);

  return (
    <AppShell
      activePage={activePage}
      onNavigate={setActivePage}
      noticeCount={notices.length}
      changedCount={changedCount}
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

      <NoticeDetailModal
        notice={selectedNotice}
        onClose={() => setSelectedNotice(null)}
      />
    </AppShell>
  );
}
