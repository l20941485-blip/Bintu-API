import { useState } from 'react';
import { Input } from '../common/Input';
import { Button } from '../common/Button';

interface QuestionInputProps {
  onAsk: (question: string) => void;
  isLoading: boolean;
  disabled?: boolean;
}

export function QuestionInput({ onAsk, isLoading, disabled }: QuestionInputProps) {
  const [question, setQuestion] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (question.trim() && !isLoading && !disabled) {
      onAsk(question.trim());
      setQuestion('');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex gap-2">
      <div className="flex-1">
        <Input
          placeholder={disabled ? 'Select a source first…' : 'Ask a question about this source…'}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={disabled || isLoading}
          aria-label="Question"
        />
      </div>
      <Button
        type="submit"
        isLoading={isLoading}
        disabled={!question.trim() || disabled}
      >
        Ask
      </Button>
    </form>
  );
}
