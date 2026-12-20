import { useState, type FormEvent } from 'react';
import { AdminNav } from './AdminNav';
import { describeAdminError, type FeedbackCategory } from '../../api/admin';
import { useAdminFeedback } from '../../hooks/useAdminFeedback';

const when = (iso: string) => iso.replace('T', ' ').slice(0, 16);

export function FeedbackPage() {
  const { list, submit } = useAdminFeedback();
  const [category, setCategory] = useState<FeedbackCategory>('bug');
  const [message, setMessage] = useState('');
  const [orgId, setOrgId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const trimmed = message.trim();
  const valid = trimmed.length >= 3 && trimmed.length <= 2000;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!valid || submitting) return;
    setSubmitting(true);
    setError(null);
    setSent(false);
    try {
      await submit({
        category,
        message: trimmed,
        page: window.location.pathname.slice(0, 200),
        organizationId: orgId.trim() || null,
      });
      setMessage('');
      setSent(true);
    } catch (err) {
      const status = (err as { status?: number }).status;
      setError(
        status === 429
          ? 'Too many submissions. You can send up to 10 per hour, so try again later.'
          : describeAdminError(err)
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Feedback</h1>

      <form onSubmit={onSubmit} className="space-y-3">
        <div className="flex flex-wrap gap-3">
          <label className="text-xs">
            Category
            <select
              className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
              value={category}
              onChange={(e) => setCategory(e.target.value as FeedbackCategory)}
            >
              <option value="bug">Bug</option>
              <option value="idea">Idea</option>
              <option value="question">Question</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label className="min-w-[14rem] flex-1 text-xs">
            Organization ID (optional)
            <input
              className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
              value={orgId}
              onChange={(e) => setOrgId(e.target.value)}
            />
          </label>
        </div>
        <label className="block text-xs">
          Message
          <textarea
            className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            rows={4}
            maxLength={2000}
            value={message}
            onChange={(e) => {
              setMessage(e.target.value);
              setSent(false);
            }}
          />
        </label>
        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={!valid || submitting}
            className="rounded-lg bg-[#1A73E8] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {submitting ? 'Sending…' : 'Send feedback'}
          </button>
          <span className="text-xs text-slate-500">{trimmed.length}/2000</span>
          {sent ? <span className="text-sm text-green-700">Thanks, feedback sent.</span> : null}
        </div>
        {error ? (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        ) : null}
      </form>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Your recent feedback</h2>
        {list.error ? (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {describeAdminError(list.error)}
          </p>
        ) : null}
        {list.data && list.data.length === 0 ? (
          <p className="text-sm text-slate-500">No feedback yet.</p>
        ) : null}
        <ul className="space-y-2">
          {(list.data ?? []).map((f) => (
            <li key={f.id} className="rounded-lg border p-3 text-sm">
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">{f.category}</span>
                <span>{f.status}</span>
                <span>{when(f.createdAt)} UTC</span>
                {f.page ? <span className="font-mono">{f.page}</span> : null}
              </div>
              <p className="mt-1 whitespace-pre-wrap break-words">{f.message}</p>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
