import { ContactLink, LegalLayout, Section } from './LegalLayout';

const PROVIDERS = [
  {
    name: 'Render',
    purpose: 'Hosts the Bintu API and web application, including its network edge',
    data: 'Requests and responses in transit, application logs',
  },
  {
    name: 'Supabase',
    purpose: 'Database, authentication and document search embeddings',
    data: 'Account, organization, usage, request, document and audit data',
  },
  {
    name: 'Upstash',
    purpose: 'Managed Redis used to enforce API rate limits',
    data: 'Short-lived request counters keyed by a hashed credential fingerprint or, for requests without a credential, the client IP address. Counters expire when the rate-limit window ends',
  },
] as const;

export function SubprocessorsPage() {
  return (
    <LegalLayout title="Subprocessors">
      <Section title="Providers that process data for us">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b">
                <th className="py-1 pr-3">Provider</th>
                <th className="py-1 pr-3">Purpose</th>
                <th className="py-1">Data</th>
              </tr>
            </thead>
            <tbody>
              {PROVIDERS.map((p) => (
                <tr key={p.name} className="border-b align-top">
                  <td className="py-1 pr-3">{p.name}</td>
                  <td className="py-1 pr-3">{p.purpose}</td>
                  <td className="py-1">{p.data}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>Our Supabase database is hosted in the Canada (Central) region.</p>
      </Section>
      <Section title="Marketplaces">
        <p>
          If you reach Bintu through RapidAPI or MCPize, that marketplace authenticates you and handles
          billing under its own terms and privacy policy. It is not a provider acting on our behalf, but
          your requests pass through it before they reach us.
        </p>
      </Section>
      <Section title="Questions">
        <p>
          To ask about a provider or be told about changes to this list, write to <ContactLink />.
        </p>
      </Section>
    </LegalLayout>
  );
}
