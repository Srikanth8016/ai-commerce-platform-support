import * as React from "react";
import { Link } from "react-router-dom";
import { Activity, ArrowRight, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { AuditResultBadge } from "@/features/audit-logs/components/audit-result-badge";
import { useAuditLogs } from "@/features/audit-logs/hooks/use-audit-logs";
import { formatDateTime } from "@/lib/utils";

export function SystemActivityCard(): React.JSX.Element {
  const activityQuery = useAuditLogs({
    page: 1,
    page_size: 5,
    sort_by: "timestamp",
    sort_dir: "desc",
  });

  const result = activityQuery.data;
  const items = result?.supported ? result.data.items : [];

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Recent System Activity</CardTitle>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link to="/audit-logs">
              <span>Full Audit Logs</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </div>
        <CardDescription>
          Recent operational, configuration, and provider events from the audit log.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {activityQuery.isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : activityQuery.isError ? (
          <p className="text-xs text-destructive">
            Unable to load recent system activity.
          </p>
        ) : result && !result.supported ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <span>
              System activity stream requires{" "}
              <code className="rounded bg-muted px-1">{result.endpoint}</code>.
              Synthetic activity events are never generated.
            </span>
          </div>
        ) : items.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            No recent operational activity recorded.
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {items.map((item) => (
              <li
                key={item.event_id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    to={`/audit-logs/${item.event_id}`}
                    className="font-mono text-accent hover:underline"
                  >
                    {item.event_type}
                  </Link>
                  <Badge variant="secondary">{item.action}</Badge>
                  <AuditResultBadge result={item.result} />
                </div>
                <time
                  dateTime={item.timestamp}
                  className="text-muted-foreground"
                >
                  {formatDateTime(item.timestamp)}
                </time>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
