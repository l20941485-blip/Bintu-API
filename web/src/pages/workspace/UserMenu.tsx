import { useEffect, useRef, useState } from 'react';
import { userInitial } from './userInitial';

interface UserMenuProps {
  signedIn: boolean;
  email: string;
  collapsed: boolean;
  onSignIn: () => void;
  onSettings: () => void;
  onDiagnostics: () => void;
  onToggleTheme: () => void;
  onSignOut: () => void;
}

const itemClass =
  'w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-left text-[#334155] dark:text-[#CBD5E1] hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D] transition-colors';

export function UserMenu({
  signedIn,
  email,
  collapsed,
  onSignIn,
  onSettings,
  onDiagnostics,
  onToggleTheme,
  onSignOut,
}: UserMenuProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const pick = (fn: () => void) => () => {
    setOpen(false);
    fn();
  };

  if (!signedIn) {
    return (
      <button
        id="railSignInBtn"
        type="button"
        onClick={onSignIn}
        title="Sign in"
        className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold bg-[#1A73E8] text-white hover:bg-[#1765CC] transition-colors"
      >
        <span className="w-6 h-6 rounded-full bg-white/20 flex items-center justify-center shrink-0">→</span>
        <span className={`truncate ${collapsed ? 'lg:hidden' : ''}`}>Sign in</span>
      </button>
    );
  }

  return (
    <div ref={rootRef} className="relative">
      {open && (
        <div
          role="menu"
          aria-label="Account menu"
          className="absolute bottom-full left-0 z-50 mb-2 w-60 rounded-xl border border-[#E2E8F0] bg-white p-1.5 shadow-lg dark:border-[#2C3240] dark:bg-[#161920]"
        >
          <p className="truncate px-3 py-1.5 text-xs text-[#64748B] dark:text-[#94A3B8]">{email || 'Signed in'}</p>
          <button type="button" role="menuitem" className={itemClass} onClick={pick(onSettings)}>
            Settings
          </button>
          <button type="button" role="menuitem" className={itemClass} onClick={pick(onToggleTheme)}>
            Toggle theme
          </button>
          <button type="button" role="menuitem" className={itemClass} onClick={pick(onDiagnostics)}>
            CORS &amp; latency
          </button>
          <div className="my-1 border-t border-[#E2E8F0] dark:border-[#2C3240]" />
          <button type="button" role="menuitem" className={itemClass} onClick={pick(onSignOut)}>
            Sign out
          </button>
        </div>
      )}
      <button
        id="railUserBtn"
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        title={email || 'Account'}
        className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[#334155] dark:text-[#CBD5E1] hover:bg-white/80 dark:hover:bg-[#1E232D] transition-colors"
      >
        <span className="w-6 h-6 rounded-full bg-[#1A73E8] text-white flex items-center justify-center text-xs font-semibold shrink-0">
          {userInitial(email)}
        </span>
        <span className={`truncate ${collapsed ? 'lg:hidden' : ''}`}>{email || 'Account'}</span>
      </button>
    </div>
  );
}
