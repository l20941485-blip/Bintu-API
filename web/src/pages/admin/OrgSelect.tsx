import { useAdminOrganizations } from '../../hooks/useAdminOrganizations';

interface OrgSelectProps {
  value: string;
  onChange: (organizationId: string) => void;
  label?: string;
  personalLabel?: string;
}

export function OrgSelect({
  value,
  onChange,
  label = 'Organization',
  personalLabel = 'Personal',
}: OrgSelectProps) {
  const orgs = useAdminOrganizations();
  const options = orgs.data ?? [];
  const useTextFallback = Boolean(orgs.error);

  return (
    <label className="min-w-[14rem] flex-1 text-xs">
      {label}
      {useTextFallback ? (
        <input
          className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
          value={value}
          placeholder="Organization ID (leave empty for personal)"
          onChange={(e) => onChange(e.target.value)}
        />
      ) : (
        <select
          className="mt-1 block w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
          value={value}
          onChange={(e) => onChange(e.target.value)}
        >
          <option value="">{personalLabel}</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name} ({o.role})
            </option>
          ))}
        </select>
      )}
    </label>
  );
}
