import * as React from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  LifeBuoy,
  MapPin,
  Package,
  RotateCcw,
  Settings,
  User,
  UserCheck,
} from "lucide-react";

import { cn } from "@/lib/utils";

const ACCOUNT_NAV_ITEMS = [
  { to: "/account", label: "Overview", icon: UserCheck, end: true },
  { to: "/account/profile", label: "Profile", icon: User, end: false },
  { to: "/account/addresses", label: "Addresses", icon: MapPin, end: false },
  { to: "/account/orders", label: "Orders", icon: Package, end: false },
  { to: "/account/returns", label: "Returns", icon: RotateCcw, end: false },
  { to: "/account/support", label: "Support", icon: LifeBuoy, end: false },
  { to: "/account/settings", label: "Settings", icon: Settings, end: false },
];

export function AccountLayout(): React.JSX.Element {
  return (
    <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
      <aside aria-label="Account navigation" className="space-y-2">
        <nav className="flex gap-1.5 overflow-x-auto pb-2 lg:flex-col lg:overflow-visible lg:pb-0">
          {ACCOUNT_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground",
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>

      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
