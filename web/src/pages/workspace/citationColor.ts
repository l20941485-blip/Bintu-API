export interface CitationColor {
  text: string;
  bg: string;
}

const PALETTE: CitationColor[] = [
  { text: 'text-[#1A73E8] dark:text-[#8AB4F8]', bg: 'bg-[#1A73E8]/10' },
  { text: 'text-[#0B8043] dark:text-[#6DD58C]', bg: 'bg-[#0B8043]/10' },
  { text: 'text-[#B45309] dark:text-[#FBBF24]', bg: 'bg-[#B45309]/10' },
  { text: 'text-[#7E22CE] dark:text-[#D8B4FE]', bg: 'bg-[#7E22CE]/10' },
  { text: 'text-[#BE185D] dark:text-[#F9A8D4]', bg: 'bg-[#BE185D]/10' },
  { text: 'text-[#0E7490] dark:text-[#67E8F9]', bg: 'bg-[#0E7490]/10' },
];

export function citationColor(ref: string): CitationColor {
  const n = Number.parseInt(ref.replace(/\D/g, ''), 10);
  if (!Number.isFinite(n) || n < 1) return PALETTE[0];
  return PALETTE[(n - 1) % PALETTE.length];
}
