export function OrganizationMark({
  name,
  logoUrl,
  className = "",
}: {
  name: string;
  logoUrl?: string;
  className?: string;
}) {
  const safeLogoUrl = logoUrl?.startsWith("/api/v1/organizations/") ? logoUrl : "";
  return (
    <span
      aria-hidden="true"
      className={`organization-mark ${className}`.trim()}
      style={safeLogoUrl ? { backgroundImage: `url("${safeLogoUrl}")` } : undefined}
    >
      {safeLogoUrl ? null : name.trim().slice(0, 1).toUpperCase() || "F"}
    </span>
  );
}
