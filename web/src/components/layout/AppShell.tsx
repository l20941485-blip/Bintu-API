import { Outlet } from 'react-router-dom';
import { TopNav } from './TopNav';

export function AppShell() {
  return (
    <div className="min-h-screen flex flex-col bg-white dark:bg-[#0F1117]">
      <TopNav />
      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  );
}
