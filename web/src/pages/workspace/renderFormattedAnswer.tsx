import { CitationBadge } from './CitationBadge';
import type { CitationItem } from './answerAdapter';

export function renderFormattedAnswer(
  text: string,
  citations: CitationItem[],
  onSelectCitation: (sourceId: string, chunkId: string) => void
) {
  if (!citations.length) return text;
  const refMap = new Map(citations.map((c) => [c.ref, c]));
  const parts = text.split(/(\[[A-Za-z0-9_-]+\])/g);
  return parts.map((part, idx) => {
    const match = part.match(/^\[([A-Za-z0-9_-]+)\]$/);
    if (match) {
      const refCode = match[1];
      const cite = refMap.get(refCode);
      if (cite) {
        return (
          <CitationBadge
            key={`${refCode}-${idx}`}
            cite={cite}
            answer={text}
            onSelect={onSelectCitation}
          />
        );
      }
    }
    return <span key={idx}>{part}</span>;
  });
}
