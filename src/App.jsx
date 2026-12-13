import { useState } from 'react';
import { INITIAL_NOTICES } from './data/mockNotices';
import AppShell from './components/layout/AppShell';
import DashboardPage from './components/pages/DashboardPage';
import AllNoticesPage from './components/pages/AllNoticesPage';
import UploadNoticePage from './components/pages/UploadNoticePage';
import NoticeDetailModal from './components/ui/NoticeDetailModal';

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [notices, setNotices] = useState(INITIAL_NOTICES);
  const [selectedNotice, setSelectedNotice] = useState(null);

  const handleAddNotice = (newNotice) => {
    setNotices((prev) => [newNotice, ...prev]);
  };

  const changedCount = notices.filter((n) => n.changeDetected).length;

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
          onAddNotice={handleAddNotice}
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
