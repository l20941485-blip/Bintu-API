import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, FileText, MessageSquare, Quote, ShieldCheck } from 'lucide-react';
import { getStoredBearerToken } from '../api/client';
import { supabase } from '../lib/supabase';

const STEPS = [
  { icon: FileText, title: 'Add a source', body: 'Upload a file, add a URL, or paste text. Bintu indexes it so questions can be checked against it.' },
  { icon: MessageSquare, title: 'Ask a question', body: 'Answers come only from the source you select, not from general knowledge.' },
  { icon: Quote, title: 'Inspect the citations', body: 'Every answer cites the passages it used. Open a citation to read the passage in context.' },
];

const focus =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-950';

export default function LandingPage() {
  const [signedIn, setSignedIn] = useState<boolean>(() => Boolean(getStoredBearerToken()));

  useEffect(() => {
    let active = true;
    void supabase.auth.getSession().then(({ data }) => {
      if (active && data.session) setSignedIn(true);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-white text-slate-800 dark:bg-slate-950 dark:text-slate-200">
      <a
        href="#main"
        className={`sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary-600 focus:px-4 focus:py-2 focus:text-white ${focus}`}
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 dark:border-slate-800">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className={`flex items-center gap-2 rounded-md font-bold ${focus}`} aria-label="Bintu home">
            <span aria-hidden="true" className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-primary-600 text-sm text-white">B</span>
            <span>Bintu</span>
          </Link>
          <nav aria-label="Main navigation" className="flex items-center gap-1 text-sm font-medium">
            <Link to="/help/getting-started" className={`inline-flex min-h-[44px] items-center rounded-md px-3 text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white ${focus}`}>
              Help
            </Link>
            <Link to="/app" className={`inline-flex min-h-[44px] items-center rounded-md px-3 text-primary-700 hover:underline dark:text-primary-300 ${focus}`}>
              {signedIn ? 'Open workspace' : 'Sign in'}
            </Link>
          </nav>
        </div>
      </header>

      <main id="main">
        <section aria-labelledby="hero-title" className="mx-auto max-w-5xl px-4 py-16 sm:px-6 sm:py-24">
          <h1 id="hero-title" className="max-w-3xl text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
            Answers you can trace back to your sources.
          </h1>
          <p className="mt-6 max-w-2xl text-lg text-slate-600 dark:text-slate-300">
            Bintu answers questions using only the source you select, cites the passages it relies on, and says so when the evidence is too thin.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/app" className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-primary-600 px-5 font-medium text-white hover:bg-primary-700 ${focus}`}>
              {signedIn ? 'Open workspace' : 'Get started'}
              <ArrowRight aria-hidden="true" className="h-4 w-4" />
            </Link>
            <Link to="/help/getting-started" className={`inline-flex min-h-[44px] items-center rounded-lg border border-slate-300 px-5 font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-900 ${focus}`}>
              Read the guide
            </Link>
          </div>
        </section>

        <section aria-labelledby="trust-title" className="border-y border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6">
            <h2 id="trust-title" className="text-2xl font-semibold">Evidence first, or no answer</h2>
            <p className="mt-3 max-w-2xl text-slate-600 dark:text-slate-300">
              When a source supports an answer, Bintu cites it. When it does not, Bintu abstains instead of guessing.
            </p>
            <div className="mt-8 grid gap-4 md:grid-cols-2">
              <figure className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-950">
                <figcaption className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
                  Illustrative example: supported answer
                </figcaption>
                <p className="mt-3 text-sm">The study enrolled 120 participants across two sites <span className="rounded bg-primary-100 px-1.5 py-0.5 text-xs font-semibold text-primary-900">[1]</span>.</p>
                <p className="mt-3 border-l-2 border-primary-500 pl-3 text-sm text-slate-600 dark:text-slate-300">[1] &quot;…a total of 120 participants were recruited from two sites…&quot;</p>
              </figure>
              <figure className="rounded-lg border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-950">
                <figcaption className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
                  Illustrative example: not enough evidence
                </figcaption>
                <p className="mt-3 text-sm">The selected source does not contain enough evidence to answer this question.</p>
              </figure>
            </div>
          </div>
        </section>

        <section aria-labelledby="how-title" className="mx-auto max-w-5xl px-4 py-14 sm:px-6">
          <h2 id="how-title" className="text-2xl font-semibold">How it works</h2>
          <ol className="mt-8 grid gap-6 md:grid-cols-3">
            {STEPS.map(({ icon: Icon, title, body }, i) => (
              <li key={title} className="rounded-lg border border-slate-200 p-5 dark:border-slate-800">
                <Icon aria-hidden="true" className="h-6 w-6 text-primary-600 dark:text-primary-300" />
                <h3 className="mt-3 font-semibold">{i + 1}. {title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="inst-title" className="mx-auto max-w-5xl px-4 pb-16 sm:px-6">
          <h2 id="inst-title" className="flex items-center gap-2 text-2xl font-semibold">
            <ShieldCheck aria-hidden="true" className="h-6 w-6 text-primary-600 dark:text-primary-300" />
            For researchers and institutions
          </h2>
          <p className="mt-3 max-w-2xl text-slate-600 dark:text-slate-300">
            Review how Bintu handles data before you adopt it.
          </p>
          {/* TODO: add accessibility statement and contact details once they exist. */}
          <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {[['/security', 'Security'], ['/privacy', 'Privacy'], ['/subprocessors', 'Subprocessors'], ['/terms', 'Terms']].map(([to, label]) => (
              <li key={to}>
                <Link to={to} className={`inline-flex min-h-[24px] items-center rounded underline hover:text-primary-700 dark:hover:text-primary-300 ${focus}`}>{label}</Link>
              </li>
            ))}
          </ul>
        </section>
      </main>

      <footer className="border-t border-slate-200 dark:border-slate-800">
        <div className="mx-auto max-w-5xl px-4 py-6 text-sm text-slate-600 dark:text-slate-400 sm:px-6">
          © Bintu
        </div>
      </footer>
    </div>
  );
}
