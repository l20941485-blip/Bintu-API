import type { ChatMessage, CitationItem } from './answerAdapter';
import { answerState } from './messageState';

const EXCERPT_MAX = 280;

function clip(text: string): string {
  const flat = text.replace(/\s+/g, ' ').trim();
  return flat.length > EXCERPT_MAX ? `${flat.slice(0, EXCERPT_MAX - 1).trimEnd()}…` : flat;
}

function formatCitation(c: CitationItem): string {
  const where = c.locator ? ` — ${c.locator}` : '';
  const head = `[${c.ref}] ${c.docName} (${c.format})${where}`;
  const excerpt = clip(c.excerpt || '');
  return excerpt ? `${head}\n  > ${excerpt}` : head;
}

export function formatAnswerText(msg: ChatMessage): string {
  const state = answerState(msg);
  const answer = (msg.answer ?? '').trim();
  if (state === 'abstained') {
    const reason = (msg.abstentionReason || answer).trim();
    return [
      'No answer given: not enough verified evidence in the selected source.',
      reason ? `Reason: ${reason}` : '',
    ]
      .filter(Boolean)
      .join('\n');
  }
  if (state === 'error') return `Error: ${answer}`;
  const citations = msg.citations ?? [];
  if (citations.length === 0) return answer;
  return `${answer}\n\nSources:\n${citations.map(formatCitation).join('\n')}`;
}

export function formatConversationText(title: string, messages: ChatMessage[]): string {
  const blocks = messages.map((m) =>
    m.role === 'user' ? `**You:** ${m.text ?? ''}` : `**Bintu RAG:**\n${formatAnswerText(m)}`
  );
  return [`# ${title}`, ...blocks].join('\n\n');
}
