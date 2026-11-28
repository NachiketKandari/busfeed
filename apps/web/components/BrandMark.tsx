import Link from "next/link";

export function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="brand" aria-label="BusFeed home" title="BusFeed home">
      <span className="brand-icon" aria-hidden="true">
        <svg viewBox="0 0 64 64" fill="none">
          <rect width="64" height="64" rx="18" fill="currentColor" />
          <path
            d="M18 19.5C18 17.6 19.6 16 21.5 16H42.5C44.4 16 46 17.6 46 19.5V37C46 38.9 44.4 40.5 42.5 40.5H34L26 48V40.5H21.5C19.6 40.5 18 38.9 18 37V19.5Z"
            fill="#F5F1E8"
          />
          <path d="M25 25H39M25 31H34" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
          <circle cx="25" cy="36" r="1.6" fill="#D9772C" />
          <circle cx="39" cy="36" r="1.6" fill="#D9772C" />
        </svg>
      </span>
      {!compact && (
        <span className="brand-word">
          BusFeed<span className="brand-period">.</span>
        </span>
      )}
    </Link>
  );
}
