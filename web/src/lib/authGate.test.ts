import { describe, expect, it } from 'vitest';
import type { Session } from '@supabase/supabase-js';
import { resolveAuthGate } from './authGate';

const session = { access_token: 'x' } as Session;

describe('resolveAuthGate', () => {
  it('shows loading while the session is unresolved and no token is stored', () => {
    expect(resolveAuthGate({ requireSignIn: true, session: undefined, hasToken: false })).toBe('loading');
    expect(resolveAuthGate({ requireSignIn: false, session: undefined, hasToken: false })).toBe('loading');
  });

  it('redirects protected routes when signed out with no token', () => {
    expect(resolveAuthGate({ requireSignIn: true, session: null, hasToken: false })).toBe('redirect');
  });

  it('keeps open routes accessible when signed out', () => {
    expect(resolveAuthGate({ requireSignIn: false, session: null, hasToken: false })).toBe('allow');
  });

  it('allows a stored bearer token without a Supabase session', () => {
    expect(resolveAuthGate({ requireSignIn: true, session: null, hasToken: true })).toBe('allow');
    expect(resolveAuthGate({ requireSignIn: true, session: undefined, hasToken: true })).toBe('allow');
  });

  it('allows a Supabase session without a stored token', () => {
    expect(resolveAuthGate({ requireSignIn: true, session, hasToken: false })).toBe('allow');
  });
});
