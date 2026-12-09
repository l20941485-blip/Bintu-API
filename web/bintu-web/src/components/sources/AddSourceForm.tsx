import { useState } from 'react';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import { validateUrl } from '../../lib/validation';
import { useAddSource } from '../../hooks/useSources';
import { useToast } from '../common/Toast';

export function AddSourceForm() {
  const [url, setUrl] = useState('');
  const [error, setError] = useState<string | undefined>();
  const addSource = useAddSource();
  const { showToast } = useToast();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const validation = validateUrl(url);
    if (!validation.success) {
      setError(validation.error);
      return;
    }

    setError(undefined);
    addSource.mutate(url, {
      onSuccess: () => {
        showToast('Source added.', 'success');
        setUrl('');
      },
      onError: () => {
        showToast('Failed to add source.', 'error');
      },
    });
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setUrl(e.target.value);
    if (error) setError(undefined);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-2">
      <div className="flex gap-2">
        <div className="flex-1">
          <Input
            placeholder="https://example.com/article"
            value={url}
            onChange={handleChange}
            error={error}
            aria-label="Source URL"
          />
        </div>
        <Button
          type="submit"
          isLoading={addSource.isPending}
          disabled={!url.trim()}
        >
          Add source
        </Button>
      </div>
    </form>
  );
}
