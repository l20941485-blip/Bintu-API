export interface HelpLink {
  id: string;
  label: string;
  to?: string;
  href?: string | null;
}

export const HELP_LINKS: HelpLink[] = [
  { id: 'getting-started', label: 'Getting started', to: '/help/getting-started' },
  { id: 'help-center', label: 'Help center', to: '/help' },
  { id: 'changelog', label: 'Changelog', href: null },
  { id: 'support', label: 'Contact support', href: null },
  { id: 'terms', label: 'Terms of service', to: '/terms' },
  { id: 'privacy', label: 'Privacy policy', to: '/privacy' },
];
