import * as React from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Boxes,
  BrainCircuit,
  CreditCard,
  FolderTree,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Menu,
  MessageSquareText,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  ReceiptText,
  RotateCcw,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Users,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PermissionName } from "@/features/auth/types/auth.types";
import { cn } from "@/lib/utils";

const appTitle =
  (import.meta.env.VITE_ADMIN_APP_NAME as string | undefined) || "AI Commerce Admin";

export interface AdminNavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: PermissionName;
  implemented?: boolean;
}

export const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  {
    label: "Overview",
    to: "/",
    icon: LayoutDashboard,
    permission: "admin:dashboard:read",
    implemented: true,
  },
  { label: "Products", to: "/products", icon: Package, implemented: true },
  { label: "Categories", to: "/categories", icon: FolderTree, implemented: true },
  {
    label: "Inventory",
    to: "/inventory",
    icon: Boxes,
    permission: "inventory:read",
    implemented: true,
  },
  { label: "Orders", to: "/orders", icon: ShoppingCart, permission: "orders:read", implemented: true },
  {
    label: "Customers",
    to: "/customers",
    icon: Users,
    permission: "admin:users:manage",
    implemented: true,
  },
  { label: "Payments", to: "/payments", icon: CreditCard, permission: "payments:read", implemented: true },
  { label: "Refunds", to: "/refunds", icon: ReceiptText, permission: "refunds:read", implemented: true },
  { label: "Returns", to: "/returns", icon: RotateCcw, permission: "returns:read", implemented: true },
  { label: "Reviews", to: "/reviews", icon: MessageSquareText, permission: "reviews:read", implemented: true },
  {
    label: "Support Tickets",
    to: "/support",
    icon: LifeBuoy,
    permission: "support:ticket:read",
    implemented: true,
  },
  {
    label: "Analytics",
    to: "/analytics",
    icon: BarChart3,
    permission: "admin:dashboard:read",
    implemented: true,
  },
  {
    label: "AI Insights",
    to: "/ai-insights",
    icon: BrainCircuit,
    permission: "admin:dashboard:read",
    implemented: true,
  },
  { label: "Settings", to: "/settings", icon: Settings, permission: "admin:dashboard:read" },
];

export function AdminShell(): React.JSX.Element {
  const { user, hasPermission, logout, logoutAll } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = React.useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = React.useState(false);
  const [profileMenuOpen, setProfileMenuOpen] = React.useState(false);

  const visibleItems = ADMIN_NAV_ITEMS.filter(
    (item) => !item.permission || hasPermission(item.permission),
  );

  const currentBreadcrumb =
    visibleItems.find(
      (item) =>
        item.to === location.pathname ||
        (item.to !== "/" && location.pathname.startsWith(`${item.to}/`)),
    )?.label ?? "Admin Portal";

  const handleLogout = async (): Promise<void> => {
    setProfileMenuOpen(false);
    setMobileDrawerOpen(false);
    await logout();
    toast.success("Signed out of Admin Portal.");
    navigate("/login", { replace: true });
  };

  const handleLogoutAll = async (): Promise<void> => {
    setProfileMenuOpen(false);
    setMobileDrawerOpen(false);
    await logoutAll();
    toast.success("All active sessions have been signed out.");
    navigate("/login", { replace: true });
  };

  const renderNavItems = (collapsed: boolean, onNavigate?: () => void): React.JSX.Element => (
    <nav aria-label="Admin sidebar navigation" className="space-y-1">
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
                <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                  Soon
                </span>
              ) : null}
            </div>
          );
        }

        return (
          <NavLink
            key={item.to}
            to={item.to}
            end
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
            className={cn(
              "flex items-center gap-2 font-bold tracking-tight text-foreground",
              sidebarCollapsed && "justify-center",
            )}
            aria-label={appTitle}
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            {!sidebarCollapsed ? <span className="truncate text-sm">{appTitle}</span> : null}
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto p-3">{renderNavItems(sidebarCollapsed)}</div>
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileDrawerOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Mobile navigation">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileDrawerOpen(false)}
          />
          <div className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-border bg-card">
            <div className="flex h-16 items-center justify-between border-b border-border px-4">
              <Link
                to="/"
                onClick={() => setMobileDrawerOpen(false)}
                className="flex items-center gap-2 text-sm font-bold text-foreground"
              >
                <ShieldCheck className="h-5 w-5 text-accent" aria-hidden="true" />
                <span>{appTitle}</span>
              </Link>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Close navigation drawer"
                onClick={() => setMobileDrawerOpen(false)}
              >
                <X className="h-5 w-5" />
              </Button>
            </div>
            <div className="flex-1 overflow-y-auto p-3">
              {renderNavItems(false, () => setMobileDrawerOpen(false))}
            </div>
          </div>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-card/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open navigation menu"
              aria-expanded={mobileDrawerOpen}
              onClick={() => setMobileDrawerOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="hidden lg:inline-flex"
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setSidebarCollapsed((prev) => !prev)}
            >
              {sidebarCollapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <PanelLeftClose className="h-4 w-4" />
              )}
            </Button>

            <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-sm">
              <span className="hidden text-muted-foreground sm:inline">Admin</span>
              <span className="hidden text-muted-foreground sm:inline" aria-hidden="true">
                /
              </span>
              <span className="truncate font-semibold text-foreground">
                {currentBreadcrumb}
              </span>
            </nav>
          </div>

          <div className="relative flex items-center gap-2">
            {user ? (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-expanded={profileMenuOpen}
                  aria-haspopup="menu"
                  onClick={() => setProfileMenuOpen((prev) => !prev)}
                  className="gap-2"
                >
                  <span className="truncate max-w-[120px] sm:max-w-none">
                    {user.first_name} {user.last_name}
                  </span>
                  <Badge variant="secondary" className="hidden sm:inline-flex">
                    {user.roles[0] ?? "admin"}
                  </Badge>
                </Button>

                {profileMenuOpen ? (
                  <div
                    role="menu"
                    aria-label="User profile menu"
                    className="absolute right-0 top-11 z-40 w-64 rounded-xl border border-border bg-card p-3 shadow-lg"
                  >
                    <div className="border-b border-border pb-2.5">
                      <p className="text-sm font-semibold text-foreground">
                        {user.first_name} {user.last_name}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">{user.email}</p>
                    </div>
                    <div className="mt-2 flex flex-col gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        role="menuitem"
                        className="justify-start"
                        onClick={() => void handleLogout()}
                      >
                        <LogOut className="h-4 w-4" aria-hidden="true" />
                        <span>Sign out</span>
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        role="menuitem"
                        className="justify-start text-destructive hover:text-destructive"
                        onClick={() => void handleLogoutAll()}
                      >
                        <LogOut className="h-4 w-4" aria-hidden="true" />
                        <span>Sign out all devices</span>
                      </Button>
                    </div>
                  </div>
                ) : null}
              </>
            ) : null}
          </div>
        </header>

        <main id="main-content" className="flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
