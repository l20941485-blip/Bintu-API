import { useState } from 'react';
import { describeAdminError } from '../../api/admin';
import { useCreateOrganization } from '../../hooks/useAdminInvites';

export function NewOrganizationForm({ onCreated }: { onCreated: (organizationId: string) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const create = useCreateOrganization();

  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-sm text-blue-600 hover:underline">
        + New organization
      </button>
    );
  }

  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (!name.trim()) return;
        create.mutate(name, {
          onSuccess: (org) => {
            onCreated(org.id);
            setName('');
            setOpen(false);
          },
        });
      }}
    >
      <label className="text-xs">
        Organization name
        <input
          className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
          value={name}
          maxLength={100}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <button
        type="submit"
        disabled={create.isPending || !name.trim()}
        className="rounded-lg bg-blue-600 px-3 py-2 text-sm text-white disabled:opacity-50"
      >
        Create
      </button>
      <button type="button" onClick={() => setOpen(false)} className="px-2 py-2 text-sm text-slate-500">
        Cancel
      </button>
      {create.error ? (
        <p role="alert" className="w-full text-sm text-red-700">
          {describeAdminError(create.error)}
        </p>
      ) : null}
    </form>
  );
}
