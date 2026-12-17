import { describe, expect, it } from 'vitest';
import { emptyThreadCopy, pendingLabel } from './emptyState';

describe('emptyThreadCopy', () => {
  it('prompts to add a source when none exist', () => {
    expect(emptyThreadCopy(null, 0).title).toBe('No sources yet');
  });

  it('prompts to choose when sources exist but none is selected', () => {
    expect(emptyThreadCopy(null, 3).title).toBe('Choose a source');
  });

  it('warns when the source is processing', () => {
    const copy = emptyThreadCopy({ name: 'Dakar.pdf', status: 'Processing' }, 1);
    expect(copy.title).toBe('Source still processing');
    expect(copy.body).toContain('Dakar.pdf');
  });

  it('warns when the source failed', () => {
    expect(emptyThreadCopy({ name: 'Dakar.pdf', status: 'Failed' }, 1).title).toBe('Source failed to process');
  });

  it('names a ready source', () => {
    expect(emptyThreadCopy({ name: 'Dakar.pdf', status: 'Ready' }, 1).title).toBe('Ask about Dakar.pdf');
  });
});

describe('pendingLabel', () => {
  it('uses the source name when known', () => {
    expect(pendingLabel('Dakar.pdf')).toContain('Dakar.pdf');
  });

  it('falls back when no source is active', () => {
    expect(pendingLabel(null)).toBe('Checking your sources for evidence…');
  });
});
