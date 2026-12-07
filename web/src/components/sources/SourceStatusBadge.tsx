import type { SourceStatus } from '../../types/source';
import { Badge } from '../common/Badge';

interface SourceStatusBadgeProps {
  status: SourceStatus;
}

export function SourceStatusBadge({ status }: SourceStatusBadgeProps) {
  const config = {
    Ready: { variant: 'success' as const, label: 'Ready', icon: '✓' },
    Processing: { variant: 'warning' as const, label: 'Processing', icon: '⟳' },
    Failed: { variant: 'error' as const, label: 'Failed', icon: '✕' },
  };

  const { variant, label, icon } = config[status];

  return (
    <Badge variant={variant}>
      <span className="mr-1" aria-hidden="true">{icon}</span>
      {label}
    </Badge>
  );
}
