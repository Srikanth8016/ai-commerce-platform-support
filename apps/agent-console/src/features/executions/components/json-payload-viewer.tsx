import * as React from "react";
import { Check, ChevronDown, ChevronRight, Copy, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { maskSensitivePayload } from "@/features/executions/utils/mask-sensitive-data";

interface JsonPayloadViewerProps {
  title: string;
  payload: unknown;
  emptyText?: string;
}

function JsonNode({
  name,
  value,
  depth,
}: {
  name?: string;
  value: unknown;
  depth: number;
}): React.JSX.Element {
  const [expanded, setExpanded] = React.useState(depth < 2);

  if (value === null) {
    return (
      <div className="font-mono text-xs leading-6">
        {name !== undefined ? (
          <span className="text-sky-700">&quot;{name}&quot;: </span>
        ) : null}
        <span className="text-muted-foreground italic">null</span>
      </div>
    );
  }

  if (typeof value === "boolean") {
    return (
      <div className="font-mono text-xs leading-6">
        {name !== undefined ? (
          <span className="text-sky-700">&quot;{name}&quot;: </span>
        ) : null}
        <span className="text-amber-700">{String(value)}</span>
      </div>
    );
  }

  if (typeof value === "number") {
    return (
      <div className="font-mono text-xs leading-6">
        {name !== undefined ? (
          <span className="text-sky-700">&quot;{name}&quot;: </span>
        ) : null}
        <span className="text-emerald-700">{value}</span>
      </div>
    );
  }

  if (typeof value === "string") {
    const isRedacted = value === "[REDACTED]";
    return (
      <div className="font-mono text-xs leading-6 break-all">
        {name !== undefined ? (
          <span className="text-sky-700">&quot;{name}&quot;: </span>
        ) : null}
        <span className={isRedacted ? "font-semibold text-destructive" : "text-foreground"}>
          &quot;{value}&quot;
        </span>
      </div>
    );
  }

  if (Array.isArray(value)) {
    return (
      <div className="font-mono text-xs leading-6">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          aria-expanded={expanded}
          className="inline-flex items-center gap-1 rounded px-1 hover:bg-muted"
        >
          {expanded ? (
            <ChevronDown className="h-3 w-3" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-3 w-3" aria-hidden="true" />
          )}
          {name !== undefined ? (
            <span className="text-sky-700">&quot;{name}&quot;: </span>
          ) : null}
          <span className="text-muted-foreground">Array({value.length})</span>
        </button>
        {expanded ? (
          <div className="ml-4 border-l border-border pl-3">
            {value.map((item, index) => (
              <JsonNode key={index} name={String(index)} value={item} depth={depth + 1} />
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    return (
      <div className="font-mono text-xs leading-6">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          aria-expanded={expanded}
          className="inline-flex items-center gap-1 rounded px-1 hover:bg-muted"
        >
          {expanded ? (
            <ChevronDown className="h-3 w-3" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-3 w-3" aria-hidden="true" />
          )}
          {name !== undefined ? (
            <span className="text-sky-700">&quot;{name}&quot;: </span>
          ) : null}
          <span className="text-muted-foreground">{`{${entries.length} keys}`}</span>
        </button>
        {expanded ? (
          <div className="ml-4 border-l border-border pl-3">
            {entries.map(([key, nested]) => (
              <JsonNode key={key} name={key} value={nested} depth={depth + 1} />
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  return <div className="font-mono text-xs">{String(value)}</div>;
}

export function JsonPayloadViewer({
  title,
  payload,
  emptyText = "No payload recorded.",
}: JsonPayloadViewerProps): React.JSX.Element {
  const [copied, setCopied] = React.useState(false);

  const maskedPayload = React.useMemo(
    () => maskSensitivePayload(payload),
    [payload],
  );

  const serialized = React.useMemo(() => {
    if (maskedPayload === undefined || maskedPayload === null) return "";
    try {
      return JSON.stringify(maskedPayload, null, 2);
    } catch {
      return String(maskedPayload);
    }
  }, [maskedPayload]);

  const handleCopy = async (): Promise<void> => {
    if (!serialized) return;
    try {
      await navigator.clipboard.writeText(serialized);
      setCopied(true);
      toast.success(`Copied masked ${title.toLowerCase()} JSON.`);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      toast.error("Unable to copy to clipboard.");
    }
  };

  return (
    <div className="space-y-2 rounded-lg border border-border bg-muted/20 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-foreground">{title}</span>
          <Badge variant="secondary" className="gap-1 text-[10px]">
            <ShieldCheck className="h-3 w-3 text-emerald-600" aria-hidden="true" />
            <span>Sensitive fields masked</span>
          </Badge>
        </div>

        {serialized ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleCopy()}
            aria-label={`Copy ${title}`}
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>{copied ? "Copied" : "Copy JSON"}</span>
          </Button>
        ) : null}
      </div>

      {maskedPayload === undefined || maskedPayload === null ? (
        <p className="text-xs text-muted-foreground">{emptyText}</p>
      ) : (
        <div className="max-h-96 overflow-auto rounded-md border border-border bg-card p-3">
          <JsonNode value={maskedPayload} depth={0} />
        </div>
      )}
    </div>
  );
}
