import { useId } from 'react';

export function BrandMark({ className = 'w-5 h-5' }: { className?: string }) {
  const gid = `bintuBrand${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  return (
    <svg className={className} viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id={gid} x1="8%" y1="4%" x2="94%" y2="96%">
          <stop offset="0%" stopColor="#22D3EE" />
          <stop offset="50%" stopColor="#6366F1" />
          <stop offset="100%" stopColor="#A855F7" />
        </linearGradient>
      </defs>
      <g
        stroke={`url(#${gid})`}
        strokeWidth="3"
        strokeLinecap="square"
        strokeLinejoin="miter"
        fill="none"
        transform="translate(14 14) scale(0.9) translate(-14.5 -14)"
      >
        <path d="M7 4V24" />
        <path d="M7 4H16L20.5 8.5V10.5L17.5 13.5H7" />
        <path d="M11.5 13.5H17.5L22 18V20L18 24H7" />
      </g>
    </svg>
  );
}
