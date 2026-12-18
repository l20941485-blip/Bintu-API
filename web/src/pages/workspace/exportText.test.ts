import { describe, expect, it } from 'vitest';
import type { ChatMessage } from './answerAdapter';
import { formatAnswerText, formatConversationText } from './exportText';

const msg = (o: Partial<ChatMessage>): ChatMessage =>
  ({ id: 'm1', role: 'assistant', ...o }) as ChatMessage;

const citation = {
  ref: '1',
  sourceId: 's1',
  chunkId: 'c1',
  docName: 'Dakar.pdf',
  format: 'PDF',
  locator: 'Section 2 > Climate',
  excerpt: 'Dakar   has a\n hot season.',
  verification: 'verified',
  origin: 'retrieved',
} as unknown as NonNullable<ChatMessage['citations']>[number];

describe('formatAnswerText', () => {
  it('appends numbered sources to a grounded answer', () => {
    const text = formatAnswerText(msg({ answer: 'It is hot [1].', citations: [citation] }));
    expect(text).toContain('It is hot [1].');
    expect(text).toContain('Sources:');
    expect(text).toContain('[1] Dakar.pdf (PDF) — Section 2 > Climate');
    expect(text).toContain('> Dakar has a hot season.');
  });

  it('returns only the answer when there are no citations', () => {
    expect(formatAnswerText(msg({ answer: 'Plain answer.' }))).toBe('Plain answer.');
  });

  it('copies an abstention without citations and states the reason once', () => {
    const text = formatAnswerText(
      msg({ answer: 'Too little evidence.', abstained: true, abstentionReason: 'Too little evidence.', citations: [citation] })
    );
    expect(text).toContain('No answer given');
    expect(text).not.toContain('Sources:');
    expect(text.match(/Too little evidence\./g)).toHaveLength(1);
  });

  it('prefixes errors', () => {
    expect(formatAnswerText(msg({ answer: 'Request failed.', isError: true }))).toBe('Error: Request failed.');
  });

  it('truncates long excerpts', () => {
    const long = { ...citation, excerpt: 'word '.repeat(200) };
    const text = formatAnswerText(msg({ answer: 'A.', citations: [long] }));
    expect(text).toContain('…');
  });
});

describe('formatConversationText', () => {
  it('writes a title and labelled turns', () => {
    const text = formatConversationText('Climate', [
      msg({ id: 'u', role: 'user', text: 'How hot is Dakar?' }),
      msg({ answer: 'Hot [1].', citations: [citation] }),
    ]);
    expect(text.startsWith('# Climate')).toBe(true);
    expect(text).toContain('**You:** How hot is Dakar?');
    expect(text).toContain('**Bintu RAG:**\nHot [1].');
  });
});
