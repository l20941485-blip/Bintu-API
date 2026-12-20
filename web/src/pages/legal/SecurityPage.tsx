import { ContactLink, LegalLayout, List, Section } from './LegalLayout';

export function SecurityPage() {
  return (
    <LegalLayout title="Security">
      <Section title="Report a vulnerability">
        <p>
          Send reports to <ContactLink />. Include what you found, how to reproduce it and the affected
          URL or endpoint. We welcome good-faith reports and will respond as soon as we can.
        </p>
        <p>
          Our contact details are also published in{' '}
          <a className="underline" href="/.well-known/security.txt">
            security.txt
          </a>
          .
        </p>
      </Section>
      <Section title="Please do not">
        <List>
          <li>Access, change or delete data that is not yours.</li>
          <li>Run tests that degrade the service for others.</li>
          <li>Publish details before we have had a reasonable chance to fix the issue.</li>
        </List>
      </Section>
    </LegalLayout>
  );
}
