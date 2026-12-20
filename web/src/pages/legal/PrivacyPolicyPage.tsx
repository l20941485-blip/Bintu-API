import { Link } from 'react-router-dom';
import { ContactLink, LegalLayout, List, Section } from './LegalLayout';
import { LEGAL, RETENTION } from './legalConfig';

export function PrivacyPolicyPage() {
  return (
    <LegalLayout title="Privacy policy">
      <Section title="Who we are">
        <p>
          {LEGAL.operator} operates Bintu from {LEGAL.country}. Questions about this policy or your
          data can be sent to <ContactLink />.
        </p>
      </Section>

      <Section title="Data we process">
        <List>
          <li>Account: your email address and display name, handled through our authentication provider.</li>
          <li>
            API keys: name, scopes, and creation, last-use and revocation times. Only a hash of each key
            is stored; the secret is shown once when you create it.
          </li>
          <li>
            Request metadata: for each API call, the time, endpoint, method, status code, latency,
            feature, quantity, whether the cache was used, the target host of any page fetched, and
            which API key and organization were used.
          </li>
          <li>
            Rate limiting: to enforce request limits, we keep a short-lived counter for each caller. The
            counter is keyed by a one-way fingerprint of your API key or token or, if you send no
            credential, by your IP address. Counters expire when the rate-limit window ends and are held
            by our rate-limiting provider.
          </li>
          <li>Usage counters: feature and quantity per event, used for plan limits and the usage dashboard.</li>
          <li>
            Gateway identity: if you reach Bintu through RapidAPI, we receive a user identifier from that
            gateway and keep usage counts against it.
          </li>
          <li>Organizations: memberships and roles, invitations (invitee email address and role), and collections.</li>
          <li>Documents you add: URL, title, visibility and revision details.</li>
          <li>Feedback you send, including the page you sent it from.</li>
          <li>Audit events: who did what, the outcome and the reason, for access decisions inside organizations.</li>
          <li>
            Page cache: extracted text of public web pages fetched for you is cached by URL. It is not
            linked to your account.
          </li>
          <li>
            Browser storage: your sign-in session, and an API key if you store one for the session, are
            kept in your browser storage.
          </li>
        </List>
      </Section>

      <Section title="How we use it">
        <List>
          <li>To provide, secure and operate the service.</li>
          <li>To enforce plan limits and measure usage.</li>
          <li>To investigate abuse and errors.</li>
          <li>To respond to feedback and support requests.</li>
        </List>
      </Section>

      <Section title="How long we keep it">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b">
                <th className="py-1 pr-3">Data</th>
                <th className="py-1">Kept for</th>
              </tr>
            </thead>
            <tbody>
              {RETENTION.map((r) => (
                <tr key={r.data} className="border-b">
                  <td className="py-1 pr-3">{r.data}</td>
                  <td className="py-1">{r.period}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Other data is kept while your account or organization exists. Backups held by our database
          provider may contain deleted data until they expire. Failed usage records are not removed when you delete your account; they expire on the schedule above.
        </p>
      </Section>

      <Section title="Your controls">
        <List>
          <li>Export your data as a JSON file from the Privacy tab of the dashboard.</li>
          <li>
            Delete your account from the Privacy tab. This removes your login, API keys, feedback, request
            and usage history and personal documents. It is blocked while you are the only owner of an
            organization.
          </li>
          <li>
            Organization owners can delete the organization, and owners and admins can export its data and
            read its audit log.
          </li>
          <li>
            Audit events are kept after deletion in anonymized form, with identifiers replaced by one-way
            hashes.
          </li>
          <li>
            For any other request about your data, write to <ContactLink />.
          </li>
        </List>
      </Section>

      <Section title="Sharing">
        <p>
          We share data only with the providers listed on the{' '}
          <Link className="underline" to="/subprocessors">
            subprocessors page
          </Link>{' '}
          and where the law requires it.
        </p>
      </Section>

      <Section title="Security">
        <List>
          <li>Traffic to Bintu uses HTTPS.</li>
          <li>API keys are stored as hashes.</li>
          <li>Database access is restricted with row-level security and service-only functions.</li>
          <li>The audit log is append-only.</li>
          <li>Fetching of public pages is limited to validated public addresses.</li>
        </List>
        <p>
          Report a vulnerability through the{' '}
          <Link className="underline" to="/security">
            security page
          </Link>
          .
        </p>
      </Section>

      <Section title="Changes">
        <p>
          Each version of this policy has a version number. When it changes, you can accept the new version
          in the Privacy tab, and we record which version you accepted.
        </p>
      </Section>
    </LegalLayout>
  );
}
