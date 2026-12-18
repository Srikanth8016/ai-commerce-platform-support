const SENSITIVE_KEY_PATTERN =
  /(password|passwd|secret|token|api[_-]?key|authorization|cookie|credential|private[_-]?key|ssn|card[_-]?number|cvv|email|phone|phone[_-]?number|address|street|postal[_-]?code|zip[_-]?code|first[_-]?name|last[_-]?name|full[_-]?name)/i;

const SENSITIVE_VALUE_PATTERNS: RegExp[] = [
  /Bearer\s+[A-Za-z0-9\-._~+/]+=*/gi,
  /\b(gsk_|sk-|pk_live_|sk_live_|eyJ)[A-Za-z0-9_\-.]{8,}\b/g,
];

const MAX_STRING_LENGTH = 2000;
const MAX_ARRAY_ITEMS = 100;
const MAX_DEPTH = 10;

function maskStringValue(value: string): string {
  let masked = value;
  for (const pattern of SENSITIVE_VALUE_PATTERNS) {
    masked = masked.replace(pattern, "[REDACTED]");
  }
  if (masked.length > MAX_STRING_LENGTH) {
    return `${masked.slice(0, MAX_STRING_LENGTH)}… [truncated ${masked.length - MAX_STRING_LENGTH} chars]`;
  }
  return masked;
}

/**
 * Recursively masks secrets, credentials, and sensitive customer PII in
 * tool execution inputs, outputs, and metadata before rendering or copying.
 */
export function maskSensitivePayload(
  value: unknown,
  depth = 0,
  seen = new WeakSet<object>(),
): unknown {
  if (value === null || value === undefined) {
    return value;
  }

  if (typeof value === "string") {
    return maskStringValue(value);
  }

  if (typeof value === "number" || typeof value === "boolean") {
    return value;
  }

  if (depth >= MAX_DEPTH) {
    return "[Max depth reached]";
  }

  if (typeof value === "object") {
    if (seen.has(value)) {
      return "[Circular]";
    }
    seen.add(value);

    if (Array.isArray(value)) {
      const sliced = value.slice(0, MAX_ARRAY_ITEMS);
      const maskedItems = sliced.map((item) =>
        maskSensitivePayload(item, depth + 1, seen),
      );
      if (value.length > MAX_ARRAY_ITEMS) {
        maskedItems.push(
          `… [${value.length - MAX_ARRAY_ITEMS} more items truncated]`,
        );
      }
      return maskedItems;
    }

    const record = value as Record<string, unknown>;
    const result: Record<string, unknown> = {};
    for (const [key, nestedValue] of Object.entries(record)) {
      if (SENSITIVE_KEY_PATTERN.test(key)) {
        result[key] = "[REDACTED]";
      } else {
        result[key] = maskSensitivePayload(nestedValue, depth + 1, seen);
      }
    }
    return result;
  }

  return String(value);
}

export function formatDurationMs(durationMs: number | null | undefined): string {
  if (durationMs === null || durationMs === undefined || Number.isNaN(durationMs)) {
    return "—";
  }
  if (durationMs < 1000) {
    return `${Math.round(durationMs)} ms`;
  }
  return `${(durationMs / 1000).toFixed(2)} s`;
}
