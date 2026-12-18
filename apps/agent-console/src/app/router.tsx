import { createBrowserRouter, type RouteObject } from "react-router-dom";

import { ConsoleShell } from "@/components/layout/console-shell";
import { AgentDetailPage } from "@/features/agents/pages/agent-detail-page";
import { AgentsPage } from "@/features/agents/pages/agents-page";
import {
  ConsoleProtectedRoute,
  GuestOnlyRoute,
} from "@/features/auth/components/route-guards";
import { AgentLoginPage } from "@/features/auth/pages/login-page";
import { AuditEventDetailPage } from "@/features/audit-logs/pages/audit-event-detail-page";
import { AuditLogsPage } from "@/features/audit-logs/pages/audit-logs-page";
import { ApprovalDetailPage } from "@/features/approvals/pages/approval-detail-page";
import { ApprovalHistoryPage } from "@/features/approvals/pages/approval-history-page";
import { ApprovalsPage } from "@/features/approvals/pages/approvals-page";
import { ConversationDetailPage } from "@/features/conversations/pages/conversation-detail-page";
import { ConversationsPage } from "@/features/conversations/pages/conversations-page";
import { EscalationDetailPage } from "@/features/escalations/pages/escalation-detail-page";
import { EscalationsPage } from "@/features/escalations/pages/escalations-page";
import { ExecutionDetailPage } from "@/features/executions/pages/execution-detail-page";
import { ExecutionsPage } from "@/features/executions/pages/executions-page";
import { NotFoundPage } from "@/features/dashboard/pages/not-found-page";
import { OverviewPage } from "@/features/dashboard/pages/overview-page";
import { SettingsPage } from "@/features/settings/pages/settings-page";

export const consoleRoutes: RouteObject[] = [
  {
    element: <GuestOnlyRoute />,
    children: [{ path: "/login", element: <AgentLoginPage /> }],
  },
  {
    element: <ConsoleProtectedRoute />,
    children: [
      {
        element: <ConsoleShell />,
        children: [
          { path: "/", element: <OverviewPage /> },
          { path: "/agents", element: <AgentsPage /> },
          { path: "/agents/:agentId", element: <AgentDetailPage /> },
          { path: "/conversations", element: <ConversationsPage /> },
          { path: "/conversations/:conversationId", element: <ConversationDetailPage /> },
          { path: "/executions", element: <ExecutionsPage /> },
          { path: "/executions/:executionId", element: <ExecutionDetailPage /> },
          { path: "/approvals", element: <ApprovalsPage /> },
          { path: "/approvals/history", element: <ApprovalHistoryPage /> },
          { path: "/approvals/:approvalId", element: <ApprovalDetailPage /> },
          { path: "/escalations", element: <EscalationsPage /> },
          { path: "/escalations/:escalationId", element: <EscalationDetailPage /> },
          { path: "/audit-logs", element: <AuditLogsPage /> },
          { path: "/audit-logs/:eventId", element: <AuditEventDetailPage /> },
          { path: "/settings", element: <SettingsPage /> },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(consoleRoutes);
