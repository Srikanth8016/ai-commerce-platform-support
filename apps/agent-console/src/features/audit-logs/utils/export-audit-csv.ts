import type { AuditLogEntry } from "@/features/audit-logs/types/audit.types";
import { maskSensitivePayload } from "@/features/executions/utils/mask-sensitive-data";

const FORMULA_PREFIX_RE = /^[=+\-@\t\r]/;

export function escapeCsvCell(raw: string | null | undefined): string {
  if (raw === null || raw === undefined) return '""';
  const safe = FORMULA_PREFIX_RE.test(raw) ? `'${raw}` : raw;
  return `"${safe.replace(/"/g, '""')}"`;
}

/**
 * Builds a sanitized CSV string strictly from the currently loaded,
 * authorized audit records (never unbounded datasets or raw secrets).
 */
export function buildAuditLogsCsv(items: AuditLogEntry[]): string {
  const headers = [
    "event_id",
    "event_type",
    "actor_type",
    "actor_id",
    "agent_name",
    "action",
    "target_resource",
    "result",
    "timestamp",
    "correlation_id",
  ];

  const rows = items.map((item) => {
    const masked = maskSensitivePayload({
      actor_id: item.actor_id,
      target_resource: item.target_resource,
    }) as { actor_id: string; target_resource: string | null };

    return [
      escapeCsvCell(item.event_id),
      escapeCsvCell(item.event_type),
      escapeCsvCell(item.actor_type),
      escapeCsvCell(masked.actor_id),
      escapeCsvCell(item.agent_name),
      escapeCsvCell(item.action),
      escapeCsvCell(masked.target_resource),
      escapeCsvCell(item.result),
      escapeCsvCell(item.timestamp),
      escapeCsvCell(item.correlation_id),
    ].join(",");
  });

  return [headers.join(","), ...rows].join("\n");
}

export function downloadAuditLogsCsv(items: AuditLogEntry[]): void {
  const csv = buildAuditLogsCsv(items);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute(
    "download",
    `agent-audit-logs-page-${new Date().toISOString().slice(0, 10)}.csv`,
  );
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
