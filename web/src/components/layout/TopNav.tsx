import { Link, useLocation, useNavigate } from 'react-router-dom';
import { clearStoredAuthState, getApiBaseUrl } from '../../api/client';
import { supabase } from '../../lib/supabase';

export function TopNav() {
  const location = useLocation();
  const navigate = useNavigate();

  const isActive = (path: string) => location.pathname === path;

  async function handleSignOut() {
    const apiBase = getApiBaseUrl().replace(/\/$/, '');
    const { data } = await supabase.auth.getSession();
    const token = data.session?.access_token;

    if (token) {
      await fetch(`${apiBase}/api/v1/auth/signout`, {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          Authorization: `Bearer ${token}`,
        },
      }).catch(() => {});
    }

    clearStoredAuthState();
    await supabase.auth.signOut();
    navigate('/login', { replace: true });
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14">
          <div className="flex items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2 text-lg font-bold text-slate-800 hover:text-primary-600 transition-colors"
              aria-label="Bintu home"
            >
              <span className="inline-flex items-center justify-center w-7 h-7 rounded-md bg-primary-600 text-white text-sm font-bold">
                B
              </span>
              <span className="hidden sm:inline">Bintu</span>
            </Link>

            <nav className="flex items-center gap-1" aria-label="Main navigation">
              <Link
                to="/"
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive('/')
                    ? 'bg-primary-50 text-primary-700'
                    : 'text-slate-600 hover:text-slate-800 hover:bg-slate-50'
                }`}
              >
                Research
              </Link>
              <Link
                to="/floor"
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive('/floor')
                    ? 'bg-primary-50 text-primary-700'
                    : 'text-slate-600 hover:text-slate-800 hover:bg-slate-50'
                }`}
              >
                Floor
              </Link>
              <Link
                to="/settings"
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive('/settings')
                    ? 'bg-primary-50 text-primary-700'
                    : 'text-slate-600 hover:text-slate-800 hover:bg-slate-50'
                }`}
              >
                Settings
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
              className="px-3 py-1.5 rounded-md text-sm font-medium text-slate-600 hover:text-slate-800 hover:bg-slate-50 transition-colors"
            >
              Sign out
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
