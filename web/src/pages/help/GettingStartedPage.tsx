const STEPS = [
  {
    title: 'Connect',
    body: 'Sign in, or open the account menu, choose Settings, then Connection and save an API key (X-API-Key). Requests go to the Bintu backend under /api/v1/.',
  },
  {
    title: 'Add a source',
    body: 'Paste a URL or upload a file in the workspace. Bintu extracts the text and splits it into chunks that can be searched.',
  },
  {
    title: 'Ask a question',
    body: 'Answers are written from your sources and cite the chunks they used. When your sources do not support an answer, Bintu says so instead of guessing.',
  },
  {
    title: 'Check the citations',
    body: 'Open a citation to see the exact passage and the source it came from before you rely on the answer.',
  },
  {
    title: 'Keep sources current',
    body: 'Refresh a source to fetch it again, or delete sources you no longer need.',
  },
];

export function GettingStartedPage() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Getting started</h1>
        <p className="mt-2 text-sm text-[#64748B] dark:text-[#94A3B8]">
          Five steps from an empty workspace to a cited answer.
        </p>
      </div>
      <ol className="space-y-4">
        {STEPS.map((step, index) => (
          <li
            key={step.title}
            className="flex gap-4 rounded-2xl border border-[#E2E8F0] bg-white p-5 dark:border-[#2C3240] dark:bg-[#161920]"
          >
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#1A73E8] text-sm font-semibold text-white">
              {index + 1}
            </span>
            <div>
              <h2 className="text-base font-semibold">{step.title}</h2>
              <p className="mt-1 text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">{step.body}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
