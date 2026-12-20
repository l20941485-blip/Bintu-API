import { ContactLink, LegalLayout, List, Section } from './LegalLayout';
import { LEGAL } from './legalConfig';

export function TermsPage() {
  return (
    <LegalLayout title="Terms of service">
      <Section title="Agreement">
        <p>
          By using Bintu you agree to these terms. If you use Bintu for an organization, you confirm that
          you may accept them on its behalf. Bintu is operated by {LEGAL.operator}.
        </p>
      </Section>

      <Section title="Accounts and API keys">
        <p>
          Keep your credentials and API keys secret. You are responsible for activity under your account
          and keys. Revoke a key in the dashboard if you think it has been exposed.
        </p>
      </Section>

      <Section title="Acceptable use">
        <p>You agree not to:</p>
        <List>
          <li>Use Bintu to reach private or internal networks, or to bypass its protections.</li>
          <li>Overload the service or interfere with other users.</li>
          <li>Use it to break the law or infringe the rights of others.</li>
          <li>Fetch content you have no right to access or process.</li>
        </List>
      </Section>

      <Section title="Your content">
        <p>
          You keep your rights in the content you add. You give us permission to process it to provide the
          service, and you confirm that you have the right to do so.
        </p>
      </Section>

      <Section title="Plans and limits">
        <p>
          Usage limits depend on your plan, and we may throttle or block requests that exceed them. The
          service is provided without an uptime guarantee and may be slow to start after idle periods.
        </p>
      </Section>

      <Section title="Organizations">
        <p>
          Organization owners control the organization and its data. Deleting an organization is permanent
          and removes its data as described in the privacy policy.
        </p>
      </Section>

      <Section title="Ending use">
        <p>
          You can delete your account at any time from the Privacy tab. We may suspend or end access for
          breaches of these terms or to protect the service.
        </p>
      </Section>

      <Section title="Disclaimers and liability">
        <p>
          Bintu is provided as is, to the extent the law allows. To the extent the law allows, we are not
          liable for indirect or consequential losses, and our total liability is limited to the amount you
          paid for the service in the previous twelve months.
        </p>
      </Section>

      <Section title="Changes and contact">
        <p>
          We may update these terms and will publish a new version number when we do. Continued use after a
          change means you accept it. Contact: <ContactLink />.
        </p>
      </Section>
    </LegalLayout>
  );
}
