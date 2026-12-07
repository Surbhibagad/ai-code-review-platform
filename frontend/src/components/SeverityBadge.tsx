interface SeverityBadgeProps {
  severity: string;
}

export function SeverityBadge({ severity }: SeverityBadgeProps) {
  const normalized = severity.toLowerCase();
  const cls = ["critical", "high", "medium", "low", "info", "none"].includes(normalized)
    ? `badge-${normalized}`
    : "badge-info";

  return <span className={`badge ${cls}`}>{normalized}</span>;
}
