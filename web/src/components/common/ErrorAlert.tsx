import { Button } from './Button';

interface ErrorAlertProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorAlert({ message, onRetry }: ErrorAlertProps) {
  return (
    <div
      className="flex items-start gap-3 p-4 rounded-lg bg-red-50 border border-red-200"
      role="alert"
      aria-live="assertive"
    >
      <span className="text-red-500 text-lg flex-shrink-0" aria-hidden="true">
        ⚠
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-red-700">{message}</p>
        {onRetry && (
          <Button variant="ghost" size="sm" onClick={onRetry} className="mt-2 text-red-700 hover:bg-red-100">
            Retry
          </Button>
        )}
      </div>
    </div>
  );
}
