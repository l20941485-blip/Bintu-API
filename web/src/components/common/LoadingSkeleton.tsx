interface LoadingSkeletonProps {
  lines?: number;
  className?: string;
}

export function LoadingSkeleton({ lines = 3, className = '' }: LoadingSkeletonProps) {
  return (
    <div className={`animate-pulse space-y-3 ${className}`} aria-label="Loading" role="status">
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className={`h-4 bg-slate-200 dark:bg-[#272C36] rounded ${i === lines - 1 ? 'w-3/4' : 'w-full'}`}
        />
      ))}
      <span className="sr-only">Loading content...</span>
    </div>
  );
}

export function CardSkeleton() {
  return (
    <div className="animate-pulse p-4 border border-slate-200 dark:border-[#2C3240] rounded-lg space-y-3" role="status">
      <div className="h-4 bg-slate-200 dark:bg-[#272C36] rounded w-3/4" />
      <div className="h-3 bg-slate-200 dark:bg-[#272C36] rounded w-1/2" />
      <div className="h-3 bg-slate-200 dark:bg-[#272C36] rounded w-full" />
      <div className="flex gap-2">
        <div className="h-6 bg-slate-200 dark:bg-[#272C36] rounded w-16" />
        <div className="h-6 bg-slate-200 dark:bg-[#272C36] rounded w-16" />
      </div>
      <span className="sr-only">Loading card...</span>
    </div>
  );
}
