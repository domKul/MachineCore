export function BrandMark({ className = "brand-mark" }: { className?: string }) {
  return (
    <span className={className} aria-hidden="true">
      <svg viewBox="0 0 40 40" role="presentation">
        <path className="brand-mark-frame" d="M20 3.5 34 11.5v17L20 36.5l-14-8v-17z" />
        <circle className="brand-mark-gear" cx="20" cy="20" r="7.2" />
        <circle className="brand-mark-core" cx="20" cy="20" r="2.3" />
        <path className="brand-mark-teeth" d="M20 9v3.8M20 27.2V31M9 20h3.8M27.2 20H31M12.2 12.2l2.7 2.7m10.2 10.2 2.7 2.7m0-15.6-2.7 2.7M14.9 25.1l-2.7 2.7" />
      </svg>
    </span>
  );
}
