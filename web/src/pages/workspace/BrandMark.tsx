export function BrandMark({ className = 'w-5 h-5' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="bintuBrandGradient" x1="10%" y1="6%" x2="92%" y2="94%">
          <stop offset="0%" stopColor="#1A73E8" />
          <stop offset="52%" stopColor="#9B72CB" />
          <stop offset="100%" stopColor="#0D9488" />
        </linearGradient>
      </defs>
      <path
        fill="url(#bintuBrandGradient)"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M6.2 4.2H15.9C19.95 4.2 22.55 6.42 22.55 9.65C22.55 11.5 21.52 12.92 19.88 13.62C21.95 14.28 23.2 15.95 23.2 18.25C23.2 21.72 20.22 23.6 15.85 23.6H6.2V4.2ZM10.3 7.8V12.15H15.35C17.48 12.15 18.65 11.24 18.65 9.95C18.65 8.66 17.48 7.8 15.35 7.8H10.3ZM10.3 15.45V20.0H15.65C17.92 20.0 19.15 19.06 19.15 17.7C19.15 16.34 17.92 15.45 15.65 15.45H10.3Z"
      />
      <circle cx="23.4" cy="5.8" r="1.75" fill="url(#bintuBrandGradient)" />
    </svg>
  );
}
