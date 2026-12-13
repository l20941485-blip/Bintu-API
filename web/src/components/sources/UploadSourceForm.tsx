import { useRef, useState } from 'react';
import { Button } from '../common/Button';
import { useToast } from '../common/Toast';
import { useUploadSource } from '../../hooks/useUploadSource';
import { UPLOAD_ACCEPT, describeUploadError } from '../../api/sources';

const ALLOWED_EXTENSIONS = UPLOAD_ACCEPT.split(',');

function hasAllowedExtension(name: string): boolean {
  const lower = name.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export function UploadSourceForm() {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | undefined>();
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const upload = useUploadSource();
  const { showToast } = useToast();

  const choose = (next: File | undefined) => {
    if (!next) return;
    if (!hasAllowedExtension(next.name)) {
      setFile(null);
      setError('Unsupported file type. Use PDF, DOCX, XLSX, Markdown, text or CSV.');
      return;
    }
    setError(undefined);
    setFile(next);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;

    upload.mutate(
      { file },
      {
        onSuccess: (result) => {
          const base = `Uploaded ${result.filename} (${result.chunk_count} chunks).`;
          showToast(result.truncated ? `${base} Content was truncated.` : base, 'success');
          setFile(null);
          if (inputRef.current) inputRef.current.value = '';
        },
        onError: (err) => showToast(describeUploadError(err), 'error'),
      }
    );
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-2">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          choose(e.dataTransfer.files?.[0]);
        }}
        className={`flex flex-col sm:flex-row sm:items-center gap-2 p-3 rounded-lg border border-dashed text-sm ${
          dragging ? 'border-slate-500 bg-slate-100' : 'border-slate-300 bg-slate-50'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={UPLOAD_ACCEPT}
          aria-label="Document file"
          className="sr-only"
          onChange={(e) => choose(e.target.files?.[0])}
        />
        <Button type="button" onClick={() => inputRef.current?.click()}>
          Choose file
        </Button>
        <span className="flex-1 truncate text-slate-600">
          {file ? file.name : 'Drop a PDF, DOCX, XLSX, Markdown, text or CSV file here'}
        </span>
        <Button type="submit" isLoading={upload.isPending} disabled={!file}>
          Upload
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-xs text-red-600">
          {error}
        </p>
      )}
    </form>
  );
}
