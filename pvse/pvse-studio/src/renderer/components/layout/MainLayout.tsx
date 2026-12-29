import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { ModelSetupModal } from '../models/ModelSetupModal';
import { useState } from 'react';

interface MainLayoutProps {
  children: React.ReactNode;
}

export function MainLayout({ children }: MainLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [setupOpen, setSetupOpen] = useState(false);

  return (
    <div className="flex min-h-screen w-full flex-col relative">
      <div
        className={`flex flex-1 flex-col ${setupOpen ? 'invisible' : ''}`}
        aria-hidden={setupOpen || undefined}
      >
        {/* Sidebar overlay (mobile) */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 z-30 bg-black/40 backdrop-blur-sm md:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        )}

        <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

        <div className="flex flex-1 flex-col overflow-hidden md:pl-64">
          <TopBar onMenuToggle={() => setSidebarOpen(true)} />
          <main className="flex-1 overflow-y-auto p-4 md:p-8">
            {children}
          </main>
        </div>
      </div>
      <ModelSetupModal onOpenChange={setSetupOpen} />
    </div>
  );
}
