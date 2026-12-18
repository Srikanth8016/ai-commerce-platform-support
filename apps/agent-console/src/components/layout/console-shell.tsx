import * as React from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckSquare,
  Cpu,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Wrench,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PermissionName } from "@/features/auth/types/auth.types";
import { cn } from "@/lib/utils";

const appTitle =
  (import.meta.env.VITE_CONSOLE_APP_NAME as string | undefined) || "AI Agentic Console";
const envName =
  (import.meta.env.VITE_ENVIRONMENT as string | undefined) || "development";

export interface ConsoleNavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: PermissionName;
  implemented?: boolean;
}

export const CONSOLE_NAV_ITEMS: ConsoleNavItem[] = [
  { label: "Overview", to: "/", icon: LayoutDashboard, implemented: true },
  { label: "Agents", to: "/agents", icon: Cpu, implemented: true },
  { label: "Conversations", to: "/conversations", icon: MessageSquare, implemented: true },
  { label: "Tool Executions", to: "/executions", icon: Wrench, implemented: true },
  { label: "Human Approvals", to: "/approvals", icon: CheckSquare, implemented: true },
  { label: "Escalations", to: "/escalations", icon: AlertTriangle, implemented: true },
  { label: "Audit Logs", to: "/audit-logs", icon: FileText, implemented: true },
  { label: "Settings", to: "/settings", icon: Settings, implemented: true },
];

export function ConsoleShell(): React.JSX.Element {
  const { user, hasPermission, logout, logoutAll } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = React.useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = React.useState(false);
  const [profileMenuOpen, setProfileMenuOpen] = React.useState(false);

  const visibleItems = CONSOLE_NAV_ITEMS.filter(
    (item) => !item.permission || hasPermission(item.permission),
  );

  const currentBreadcrumb =
    visibleItems.find(
      (item) =>
        item.to === location.pathname ||
        (item.to !== "/" && location.pathname.startsWith(`${item.to}/`)),
    )?.label ?? "Agentic AI Console";

  const handleLogout = async (): Promise<void> => {
    setProfileMenuOpen(false);
    setMobileDrawerOpen(false);
    await logout();
    toast.success("Signed out of Agentic AI Console.");
    navigate("/login", { replace: true });
  };

  const handleLogoutAll = async (): Promise<void> => {
    setProfileMenuOpen(false);
    setMobileDrawerOpen(false);
    await logoutAll();
    toast.success("All active sessions have been signed out.");
    navigate("/login", { replace: true });
  };

  const renderNavItems = (
    collapsed: boolean,
    onNavigate?: () => void,
  ): React.JSX.Element => (
    <nav aria-label="Agent console navigation" className="space-y-1">
      {visibleItems.map((item) => {
        const Icon = item.icon;
        if (!item.implemented) {
          return (
            <div
              key={item.to}
              aria-disabled="true"
              title={`${item.label} (Coming soon)`}
              className={cn(
                "flex items-center justify-between rounded-lg px-3 py-2 text-sm text-muted-foreground/70",
                collapsed && "justify-center px-2",
              )}
            >
              <div className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!collapsed ? <span className="truncate">{item.label}</span> : null}
              </div>
              {!collapsed ? (
                <Badge variant="secondary" className="text-[10px]">
                  Soon
                </Badge>
              ) : null}
            </div>
          );
        }

        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
                collapsed && "justify-center px-2",
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            {!collapsed ? <span className="truncate">{item.label}</span> : null}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        aria-label="Desktop sidebar"
        className={cn(
          "hidden shrink-0 flex-col border-r border-border bg-card transition-all lg:flex",
          sidebarCollapsed ? "w-16" : "w-64",
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-border px-4">
          <Link
            to="/"
            aria-label={appTitle}
            className="flex items-center gap-2 font-bold tracking-tight text-foreground"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Bot className="h-4 w-4" aria-hidden="true" />
            </span>
            {!sidebarCollapsed ? (
              <span className="truncate text-sm">{appTitle}</span>
            ) : null}
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto p-3">
          {renderNavItems(sidebarCollapsed)}
        </div>

        <div className="border-t border-border p-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setSidebarCollapsed((prev) => !prev)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="w-full justify-center"
          >
            {sidebarCollapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                <span>Collapse</span>
              </>
            )}
          </Button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileDrawerOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          className="fixed inset-0 z-50 flex lg:hidden"
        >
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileDrawerOpen(false)}
          />
          <div className="relative z-10 flex w-72 flex-col bg-card p-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-border pb-4">
              <span className="flex items-center gap-2 font-bold text-foreground">
                <Bot className="h-5 w-5 text-accent" aria-hidden="true" />
                <span>{appTitle}</span>
              </span>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Close navigation drawer"
                onClick={() => setMobileDrawerOpen(false)}
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </Button>
            </div>
            <div className="mt-4 flex-1 overflow-y-auto">
              {renderNavItems(false, () => setMobileDrawerOpen(false))}
            </div>
          </div>
        </div>
      ) : null}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-card/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open navigation menu"
              onClick={() => setMobileDrawerOpen(true)}
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </Button>
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted-foreground">Console</span>
              <span className="text-muted-foreground">/</span>
              <span className="font-semibold text-foreground">{currentBreadcrumb}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Badge variant="secondary" className="hidden uppercase sm:inline-flex">
              {envName}
            </Badge>

            <div className="relative">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setProfileMenuOpen((prev) => !prev)}
                aria-expanded={profileMenuOpen}
                aria-haspopup="menu"
              >
                <span className="truncate max-w-[140px]">
                  {user?.first_name} {user?.last_name}
                </span>
              </Button>

              {profileMenuOpen ? (
                <div
                  role="menu"
                  className="absolute right-0 mt-2 w-56 rounded-xl border border-border bg-card p-1.5 shadow-lg"
                >
                  <div className="border-b border-border px-3 py-2 text-xs">
                    <p className="font-medium text-foreground">{user?.email}</p>
                    <p className="text-muted-foreground">
                      Roles: {user?.roles.join(", ")}
                    </p>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => void handleLogout()}
                    className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-foreground hover:bg-muted"
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>Sign out</span>
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => void handleLogoutAll()}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-destructive hover:bg-red-50"
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>Sign out all devices</span>
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        </header>

        <main id="main-content" className="flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
