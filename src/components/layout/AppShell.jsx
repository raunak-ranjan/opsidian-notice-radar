import { useState } from 'react';
import Sidebar from './Sidebar';
import Header from './Header';

export default function AppShell({
  activePage,
  onNavigate,
  noticeCount,
  changedCount,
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
        changedCount={changedCount}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          activePage={activePage}
          onOpenMobileMenu={() => setMobileOpen(true)}
          onNavigate={onNavigate}
        />

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
