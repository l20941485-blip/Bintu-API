export interface HelpLink {
  id: string;
  label: string;
  href: string | null;
}

export const HELP_LINKS: HelpLink[] = [
  { id: 'getting-started', label: 'Getting started', href: 'https://github.com/l20941485-blip/Bintu-API#readme' },
  { id: 'help-center', label: 'Help center', href: null },
  { id: 'changelog', label: 'Changelog', href: null },
  { id: 'support', label: 'Contact support', href: null },
  { id: 'terms', label: 'Terms of service', href: null },
  { id: 'privacy', label: 'Privacy policy', href: null },
];
