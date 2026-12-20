import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { LEGAL } from './legalConfig';

const LINKS = [
  { to: '/privacy', label: 'Privacy policy' },
  { to: '/terms', label: 'Terms' },
  { to: '/subprocessors', label: 'Subprocessors' },
  { to: '/security', label: 'Security' },
];

export function LegalLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto max-w-3xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <nav aria-label="Legal" className="flex flex-wrap items-center gap-3 border-b pb-3 text-sm">
        {LINKS.map((l) => (
          <Link key={l.to} to={l.to} className="text-slate-600 hover:underline dark:text-slate-300">
            {l.label}
          </Link>
        ))}
        <Link to="/" className="ml-auto text-slate-500 hover:underline">
          Back to app
        </Link>
      </nav>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-xs text-slate-500">
        Version {LEGAL.version} - last updated {LEGAL.updated}
      </p>
      <div className="space-y-6 text-sm leading-6">{children}</div>
    </main>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function List({ children }: { children: ReactNode }) {
  return <ul className="list-disc space-y-1 pl-5">{children}</ul>;
}

export function ContactLink() {
  return (
    <a className="underline" href={`mailto:${LEGAL.contactEmail}`}>
      {LEGAL.contactEmail}
    </a>
  );
}
