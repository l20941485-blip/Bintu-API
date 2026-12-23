import { Link, NavLink, Outlet } from 'react-router-dom';

const NAV = [
  { to: '/help', label: 'Help center', end: true },
  { to: '/help/getting-started', label: 'Getting started', end: false },
];

export function HelpLayout() {
  return (
    <div className="min-h-screen bg-[#F8FAFD] text-[#1E293B] dark:bg-[#0F1117] dark:text-[#E2E8F0]">
      <header className="border-b border-[#E2E8F0] bg-white dark:border-[#272C36] dark:bg-[#161920]">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-6 py-4">
          <Link to="/app" className="text-sm font-semibold text-[#1A73E8] hover:underline">
            ← Back to Bintu
          </Link>
          <nav aria-label="Help" className="flex gap-4 text-sm">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  isActive
                    ? 'font-semibold text-[#1A73E8]'
                    : 'font-medium text-[#475569] hover:text-[#1A73E8] dark:text-[#94A3B8]'
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-4xl px-6 py-10">
        <Outlet />
      </main>
    </div>
  );
}
