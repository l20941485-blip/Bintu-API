import { useEffect, useState, type FormEvent } from 'react';
import { getApiBaseUrl } from '../api/client';

interface FloorItem {
  id: string;
  title: string;
  content: string;
  created_at: string;
}

interface FloorMatch {
  id: string;
  title: string;
  score: number;
}

export function FloorPanel() {
  const baseUrl = getApiBaseUrl();
  const [items, setItems] = useState<FloorItem[]>([]);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState<string | null>(null);
  const [matches, setMatches] = useState<FloorMatch[]>([]);
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);

  async function loadKb() {
    const res = await fetch(`${baseUrl}/api/v1/floor/kb`);
    if (!res.ok) throw new Error(`GET /kb failed (${res.status})`);
    const data = (await res.json()) as { items?: FloorItem[] };
    setItems(data.items ?? []);
  }

  useEffect(() => {
    loadKb().catch((err: unknown) => {
      setStatus(err instanceof Error ? err.message : 'Failed to load floor KB');
    });
  }, []);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setBusy(true);
    setStatus('');
    try {
      const res = await fetch(`${baseUrl}/api/v1/floor/kb`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: title.trim(), content: content.trim() }),
      });
      if (!res.ok) throw new Error(`POST /kb failed (${res.status})`);
      setTitle('');
      setContent('');
      await loadKb();
      setStatus('Saved to Supabase.');
    } catch (err: unknown) {
      setStatus(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(id: string) {
    setBusy(true);
    setStatus('');
    try {
      const res = await fetch(`${baseUrl}/api/v1/floor/kb/${encodeURIComponent(id)}`, {
        method: 'DELETE',
      });
      if (!res.ok) throw new Error(`DELETE /kb failed (${res.status})`);
      await loadKb();
      setStatus('Deleted note.');
    } catch (err: unknown) {
      setStatus(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleChat(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    setStatus('');
    try {
      const res = await fetch(`${baseUrl}/api/v1/floor/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query.trim() }),
      });
      if (!res.ok) throw new Error(`POST /chat failed (${res.status})`);
      const data = (await res.json()) as { answer?: string; matches?: FloorMatch[] };
      setAnswer(data.answer ?? '');
      setMatches(data.matches ?? []);
    } catch (err: unknown) {
      setStatus(err instanceof Error ? err.message : 'Chat failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 820, margin: '2rem auto', padding: '0 1rem', fontFamily: 'sans-serif' }}>
      <h2>Floor — Store &amp; Chat</h2>
      {status && <p style={{ color: '#334155' }}>{status}</p>}

      <form onSubmit={handleSave} style={{ display: 'grid', gap: '0.5rem', marginBottom: '1.5rem' }}>
        <h3>Save Note</h3>
        <input
          type="text"
          placeholder="Note title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          disabled={busy}
        />
        <textarea
          rows={4}
          placeholder="Plain text note content..."
          value={content}
          onChange={(e) => setContent(e.target.value)}
          disabled={busy}
        />
        <button type="submit" disabled={busy}>Save to KB</button>
      </form>

      <form onSubmit={handleChat} style={{ display: 'grid', gap: '0.5rem', marginBottom: '1.5rem' }}>
        <h3>Chat with Saved Notes</h3>
        <input
          type="text"
          placeholder="Ask a question..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={busy}
        />
        <button type="submit" disabled={busy}>Ask</button>
      </form>

      {answer !== null && (
        <div style={{ padding: '0.75rem', border: '1px solid #cbd5e1', marginBottom: '1.5rem' }}>
          <strong>Answer:</strong>
          <p>{answer}</p>
          {matches.length > 0 && (
            <small>
              Matches: {matches.map((m) => `${m.title} (${m.score})`).join(', ')}
            </small>
          )}
        </div>
      )}

      <h3>Saved Notes ({items.length})</h3>
      {items.length === 0 ? (
        <p>No notes saved yet.</p>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0, display: 'grid', gap: '0.75rem' }}>
          {items.map((item) => (
            <li key={item.id} style={{ border: '1px solid #e2e8f0', padding: '0.75rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong>{item.title}</strong>
                <button type="button" onClick={() => handleDelete(item.id)} disabled={busy}>
                  Delete
                </button>
              </div>
              <p style={{ marginTop: '0.4rem' }}>{item.content}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
