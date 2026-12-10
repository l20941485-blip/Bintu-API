import { useEffect, useRef } from 'react';
import {
  askSourceQuestion,
  mapAnswerResponseToResult,
} from '../api/answers';
import {
  ApiError,
  clearStoredAuthState,
  persistAuthSession,
} from '../api/client';
import {
  addSource,
  askKnowledgeBase,
  fetchSources,
} from '../api/sources';
import { supabase } from '../lib/supabase';
import type { AnswerResult } from '../types/chat';
import type { Source } from '../types/source';

const workspaceHtmlUrl = new URL(
  './bintu_rag_web_research_workspace.html',
  import.meta.url,
).href;

interface BridgeUser {
  id: string;
  email: string | null;
  name: string;
}

function toBridgeUser(
  user: { id: string; email?: string | null; user_metadata?: Record<string, unknown> } | null
): BridgeUser | null {
  if (!user) return null;
  const metaName =
    typeof user.user_metadata?.full_name === 'string'
      ? user.user_metadata.full_name
      : typeof user.user_metadata?.name === 'string'
        ? user.user_metadata.name
        : null;
  const fallbackName = user.email ? user.email.split('@')[0] : 'Researcher';
  return {
    id: user.id,
    email: user.email ?? null,
    name: metaName?.trim() || fallbackName,
  };
}

function getErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.message || `Request failed (${err.status})`;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return 'Unexpected backend error';
}

export function WorkspacePage() {
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const currentUserRef = useRef<BridgeUser | null>(null);

  const postToIframe = (payload: Record<string, unknown>) => {
    const targetWindow = iframeRef.current?.contentWindow;
    if (!targetWindow) return;
    targetWindow.postMessage(payload, window.location.origin);
  };

  useEffect(() => {
    let active = true;

    const syncSession = async () => {
      try {
        const { data } = await supabase.auth.getSession();
        if (!active) return;
        const session = data.session;
        if (session?.access_token) {
          persistAuthSession(session.access_token, session.user?.email);
          const mapped = toBridgeUser(session.user);
          currentUserRef.current = mapped;
          postToIframe({ type: 'BINTU_AUTH_STATE', user: mapped });
        } else {
          clearStoredAuthState();
          currentUserRef.current = null;
          postToIframe({ type: 'BINTU_AUTH_STATE', user: null });
        }
      } catch {
        if (!active) return;
        postToIframe({ type: 'BINTU_AUTH_STATE', user: currentUserRef.current });
      }
    };

    syncSession();

    const { data: authListener } = supabase.auth.onAuthStateChange((_event, session) => {
      if (session?.access_token) {
        persistAuthSession(session.access_token, session.user?.email);
        const mapped = toBridgeUser(session.user);
        currentUserRef.current = mapped;
        postToIframe({ type: 'BINTU_AUTH_STATE', user: mapped });
      } else {
        clearStoredAuthState();
        currentUserRef.current = null;
        postToIframe({ type: 'BINTU_AUTH_STATE', user: null });
      }
    });

    const handleMessage = async (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (!iframeRef.current || event.source !== iframeRef.current.contentWindow) return;
      const data = event.data;
      if (!data || typeof data !== 'object' || typeof data.type !== 'string') return;

      if (data.type === 'BINTU_READY') {
        postToIframe({ type: 'BINTU_AUTH_STATE', user: currentUserRef.current });
        try {
          const sources: Source[] = await fetchSources();
          postToIframe({ type: 'BINTU_SOURCES', sources });
        } catch (err) {
          postToIframe({
            type: 'BINTU_SOURCES_ERROR',
            message: getErrorMessage(err),
          });
        }
        return;
      }

      if (data.type === 'BINTU_INGEST_SOURCE') {
        const requestId = typeof data.requestId === 'string' ? data.requestId : '';
        const url = typeof data.url === 'string' ? data.url.trim() : '';
        if (!url) {
          postToIframe({
            type: 'BINTU_ERROR',
            requestId,
            message: 'Please provide a valid URL to ingest.',
          });
          return;
        }
        try {
          await addSource(url);
          const sources = await fetchSources();
          postToIframe({ type: 'BINTU_SOURCES', requestId, sources });
        } catch (err) {
          postToIframe({
            type: 'BINTU_ERROR',
            requestId,
            message: getErrorMessage(err),
          });
        }
        return;
      }

      if (data.type === 'BINTU_ASK') {
        const requestId = typeof data.requestId === 'string' ? data.requestId : '';
        const prompt = typeof data.prompt === 'string' ? data.prompt.trim() : '';
        const sourceId = typeof data.sourceId === 'string' && data.sourceId.trim()
          ? data.sourceId.trim()
          : null;

        if (!prompt) {
          postToIframe({
            type: 'BINTU_ERROR',
            requestId,
            message: 'Prompt cannot be empty.',
          });
          return;
        }

        try {
          let result: AnswerResult;
          if (sourceId) {
            result = await askSourceQuestion(sourceId, prompt);
          } else {
            const rawAnswer = await askKnowledgeBase(prompt);
            result = mapAnswerResponseToResult(rawAnswer);
          }
          postToIframe({
            type: 'BINTU_ANSWER',
            requestId,
            result,
          });
        } catch (err) {
          postToIframe({
            type: 'BINTU_ERROR',
            requestId,
            message: getErrorMessage(err),
          });
        }
      }
    };

    window.addEventListener('message', handleMessage);
    return () => {
      active = false;
      authListener.subscription.unsubscribe();
      window.removeEventListener('message', handleMessage);
    };
  }, []);

  return (
    <div className="min-h-screen h-dvh w-full max-w-full min-w-0 bg-white overflow-hidden print:h-auto print:min-h-0 print:overflow-visible">
      <iframe
        ref={iframeRef}
        src={workspaceHtmlUrl}
        title="Bintu Research Workspace"
        className="block h-full w-full max-w-full min-w-0 border-0 print:h-auto"
      />
    </div>
  );
}
