import { Link } from 'react-router-dom';

export function HelpCenterPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Help center</h1>
        <p className="mt-2 text-sm text-[#64748B] dark:text-[#94A3B8]">
          Guides for working with your sources and getting answers you can check.
        </p>
      </div>
      <Link
        to="/help/getting-started"
        className="block rounded-2xl border border-[#E2E8F0] bg-white p-5 transition-colors hover:border-[#1A73E8] dark:border-[#2C3240] dark:bg-[#161920]"
      >
        <h2 className="text-base font-semibold">Getting started</h2>
        <p className="mt-1 text-sm text-[#64748B] dark:text-[#94A3B8]">
          Connect, add your first source, ask a question and check its citations.
        </p>
      </Link>
    </div>
  );
}
