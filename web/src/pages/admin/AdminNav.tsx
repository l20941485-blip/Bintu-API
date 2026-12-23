import { NavLink } from 'react-router-dom';

const TABS = [
  { to: '/admin/keys', label: 'API keys' },
  { to: '/admin/usage', label: 'Usage' },
  { to: '/admin/plan', label: 'Plan' },
  { to: '/admin/members', label: 'Members' },
  { to: '/admin/requests', label: 'Requests' },
  { to: '/admin/feedback', label: 'Feedback' },
  { to: '/admin/privacy', label: 'Privacy' },
];

export function AdminNav() {
  return (
    <nav aria-label="Admin" className="flex flex-wrap items-center gap-1 border-b pb-3 text-sm">
      {TABS.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          className={({ isActive }) =>
            `rounded-lg px-3 py-1.5 ${
              isActive
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
            }`
          }
        >
          {tab.label}
        </NavLink>
      ))}
      <NavLink to="/app" className="ml-auto px-3 py-1.5 text-slate-500 hover:underline">
        Back to app
      </NavLink>
    </nav>
  );
}
