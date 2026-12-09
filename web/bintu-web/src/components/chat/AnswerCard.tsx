import type { Confidence } from '../../types/chat';
import type { Citation } from '../../types/citation';
import { CitationList } from './CitationList';
import { Badge } from '../common/Badge';
import { Button } from '../common/Button';
import { useToast } from '../common/Toast';

interface AnswerCardProps {
  answer: string;
  citations: Citation[];
  confidence: Confidence;
  hasRelevantInfo: boolean;
}

function renderAnswerWithCitations(answer: string) {
  // Split on citation markers like [1], [2], etc.
  const parts = answer.split(/(\[\d+\])/g);

  return parts.map((part, index) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const num = match[1];
      return (
        <a
          key={index}
          href={`#citation-${num}`}
          className="inline-flex items-center justify-center w-5 h-5 mx-0.5 rounded-full bg-primary-100 text-primary-700 text-xs font-bold hover:bg-primary-200 focus:outline-none focus:ring-2 focus:ring-primary-500 align-middle"
          title={`See citation ${num}`}
          aria-label={`See citation ${num}`}
          onClick={(e) => {
            e.preventDefault();
            const el = document.getElementById(`citation-${num}`);
            if (el) {
              el.scrollIntoView({ behavior: 'smooth', block: 'center' });
              el.classList.add('ring-2', 'ring-primary-400');
              setTimeout(() => el.classList.remove('ring-2', 'ring-primary-400'), 2000);
            }
          }}
        >
          {num}
        </a>
      );
    }
    return <span key={index}>{part}</span>;
  });
}

export function AnswerCard({ answer, citations, confidence, hasRelevantInfo }: AnswerCardProps) {
  const { showToast } = useToast();

  const handleCopy = () => {
    navigator.clipboard.writeText(answer).then(() => {
      showToast('Answer copied to clipboard.', 'success');
    }).catch(() => {
      showToast('Failed to copy.', 'error');
    });
  };

  const confidenceConfig = {
    high: { variant: 'success' as const, label: 'High confidence' },
    medium: { variant: 'warning' as const, label: 'Medium confidence' },
    low: { variant: 'error' as const, label: 'Low confidence' },
  };

  if (!hasRelevantInfo) {
    return (
      <div className="p-4 rounded-lg border border-amber-200 bg-amber-50">
        <p className="text-sm text-amber-800">
          No relevant information found in this source.
        </p>
      </div>
    );
  }

  return (
    <div className="p-4 rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center justify-between mb-3">
        <Badge variant={confidenceConfig[confidence].variant}>
          {confidenceConfig[confidence].label}
        </Badge>
        <Button size="sm" variant="ghost" onClick={handleCopy}>
          Copy answer
        </Button>
      </div>
      <div className="text-sm text-slate-700 leading-relaxed">
        {renderAnswerWithCitations(answer)}
      </div>
      <CitationList citations={citations} />
    </div>
  );
}
