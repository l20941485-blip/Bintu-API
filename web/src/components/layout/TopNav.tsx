import { Link, useLocation, useNavigate } from 'react-router-dom';
import { BrandMark } from '../../pages/workspace/BrandMark';
import { signOutEverywhere } from '../../lib/signOut';

export function TopNav() {
  const location = useLocation();
  const navigate = useNavigate();

  const isActive = (path: string) => location.pathname === path;

  async function handleSignOut() {
    await signOutEverywhere();
    navigate('/', { replace: true });
  }

  return (
    <header className="border-b border-slate-200 bg-white dark:border-[#272C36] dark:bg-[#161920]">
      <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14">
          <div className="flex items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2 text-lg font-bold text-slate-800 dark:text-[#E2E8F0] hover:text-primary-600 transition-colors"
              aria-label="Bintu home"
            >
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-xl bg-surface-muted border border-line shrink-0">
                <BrandMark className="w-4 h-4" />
              </span>
              <span className="hidden sm:inline leading-none">Bintu</span>
            </Link>

            <nav className="flex items-center gap-1" aria-label="Main navigation">
              <Link
                to="/"
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive('/')
                    ? 'bg-primary-50 text-primary-700 dark:bg-[#1E232D] dark:text-[#8AB4F8]'
                    : 'text-slate-600 hover:text-slate-800 hover:bg-slate-50 dark:text-[#94A3B8] dark:hover:text-[#E2E8F0] dark:hover:bg-[#1E232D]'
                }`}
              >
                Research
              </Link>
              <Link
                to="/data"
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive('/data')
                    ? 'bg-primary-50 text-primary-700 dark:bg-[#1E232D] dark:text-[#8AB4F8]'
                    : 'text-slate-600 hover:text-slate-800 hover:bg-slate-50 dark:text-[#94A3B8] dark:hover:text-[#E2E8F0] dark:hover:bg-[#1E232D]'
                }`}
              >
                Data
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <Link
              to="/"
              className="inline-flex items-center px-3 py-1.5 rounded-lg text-sm font-medium bg-primary-600 text-white hover:bg-primary-700 transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2"
            >
              + New source
            </Link>
            <button
              type="button"
              onClick={handleSignOut}
              className="px-3 py-1.5 rounded-md text-sm font-medium text-slate-600 hover:text-slate-800 hover:bg-slate-50 dark:text-[#94A3B8] dark:hover:text-[#E2E8F0] dark:hover:bg-[#1E232D] transition-colors"
            >
              Sign out
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
