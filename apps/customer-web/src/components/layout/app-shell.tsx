import * as React from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Heart,
  LogOut,
  Menu,
  Search,
  ShoppingBag,
  Store,
  User as UserIcon,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { AssistantEntryButton } from "@/features/ai-assistant/components/assistant-entry-button";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { useCartSummary } from "@/features/cart/hooks/use-cart";
import { useWishlist } from "@/features/wishlist/hooks/use-wishlist";
import { cn } from "@/lib/utils";

const appTitle =
  (import.meta.env.VITE_CUSTOMER_APP_NAME as string | undefined) || "AI Commerce Store";

export function AppShell(): React.JSX.Element {
  const { user, isAuthenticated, logout } = useAuth();
  const { data: cartSummary } = useCartSummary();
  const { data: wishlist } = useWishlist();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false);
  const [headerSearch, setHeaderSearch] = React.useState("");

  const cartCount = cartSummary?.total_quantity ?? 0;
  const wishlistCount = isAuthenticated ? (wishlist?.item_count ?? 0) : 0;

  const handleLogout = async (): Promise<void> => {
    await logout();
    setMobileMenuOpen(false);
    toast.success("You have been signed out.");
    navigate("/");
  };

  const handleSearchSubmit = (event: React.FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    const trimmed = headerSearch.trim();
    setMobileMenuOpen(false);
    if (trimmed) {
      navigate(`/products?search=${encodeURIComponent(trimmed)}`);
    } else {
      navigate("/products");
    }
  };

  const handleWishlistClick = (): void => {
    setMobileMenuOpen(false);
    if (!isAuthenticated) {
      toast.info("Sign in to view your saved wishlist.");
      navigate("/login");
      return;
    }
    navigate("/wishlist");
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }): string =>
    cn(
      "text-sm font-medium transition-colors hover:text-foreground",
      isActive ? "text-foreground" : "text-muted-foreground",
    );

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Skip to main content
      </a>
      <header className="sticky top-0 z-40 border-b border-border bg-card/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2 text-lg font-bold tracking-tight text-foreground"
              aria-label={appTitle}
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Store className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="truncate">{appTitle}</span>
            </Link>
            <nav aria-label="Primary navigation" className="hidden items-center gap-5 md:flex">
              <NavLink to="/" end className={navLinkClass}>
                Home
              </NavLink>
              <NavLink to="/products" className={navLinkClass}>
                Catalog
              </NavLink>
              <NavLink to="/assistant" className={navLinkClass}>
                Assistant
              </NavLink>
              {isAuthenticated ? (
                <NavLink to="/account" className={navLinkClass}>
                  Account
                </NavLink>
              ) : null}
            </nav>
          </div>

          <form
            onSubmit={handleSearchSubmit}
            role="search"
            className="hidden max-w-sm flex-1 md:block"
          >
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <input
                type="search"
                value={headerSearch}
                onChange={(e) => setHeaderSearch(e.target.value)}
                aria-label="Search products"
                placeholder="Search products..."
                className="h-9 w-full rounded-md border border-input bg-card pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent"
              />
            </div>
          </form>

          <div className="flex items-center gap-1.5">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={handleWishlistClick}
              aria-label={`Wishlist, ${wishlistCount} ${wishlistCount === 1 ? "item" : "items"}`}
              className="relative"
            >
              <Heart className="h-5 w-5 text-foreground" aria-hidden="true" />
              {wishlistCount > 0 ? (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold text-accent-foreground">
                  {wishlistCount}
                </span>
              ) : null}
            </Button>

            <Button
              variant="ghost"
              size="icon"
              asChild
              className="relative"
            >
              <Link
                to="/cart"
                onClick={() => setMobileMenuOpen(false)}
                aria-label={`Shopping cart, ${cartCount} ${cartCount === 1 ? "item" : "items"}`}
              >
                <ShoppingBag className="h-5 w-5 text-foreground" aria-hidden="true" />
                {cartCount > 0 ? (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold text-primary-foreground">
                    {cartCount}
                  </span>
                ) : null}
              </Link>
            </Button>

            <div className="hidden items-center gap-2 pl-1 md:flex">
              {isAuthenticated && user ? (
                <>
                  <Button variant="outline" size="sm" asChild>
                    <Link to="/account/profile">
                      <UserIcon className="h-4 w-4" aria-hidden="true" />
                      <span>{user.first_name}</span>
                    </Link>
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => void handleLogout()}>
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>Sign out</span>
                  </Button>
                </>
              ) : (
                <>
                  <Button variant="ghost" size="sm" asChild>
                    <Link to="/login">Sign in</Link>
                  </Button>
                  <Button size="sm" asChild>
                    <Link to="/register">Create account</Link>
                  </Button>
                </>
              )}
            </div>

            <Button
              variant="ghost"
              size="icon"
              className="md:hidden"
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-nav-panel"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </Button>
          </div>
        </div>

        {mobileMenuOpen ? (
          <div
            id="mobile-nav-panel"
            className="border-t border-border bg-card px-4 py-4 md:hidden"
          >
            <form onSubmit={handleSearchSubmit} role="search" className="mb-4">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={headerSearch}
                  onChange={(e) => setHeaderSearch(e.target.value)}
                  aria-label="Search products mobile"
                  placeholder="Search products..."
                  className="h-9 w-full rounded-md border border-input bg-card pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent"
                />
              </div>
            </form>

            <nav aria-label="Mobile navigation" className="flex flex-col space-y-3">
              <Link
                to="/"
                className="text-sm font-medium text-foreground"
                onClick={() => setMobileMenuOpen(false)}
              >
                Home
              </Link>
              <Link
                to="/products"
                className="text-sm font-medium text-foreground"
                onClick={() => setMobileMenuOpen(false)}
              >
                Catalog
              </Link>
              <Link
                to="/assistant"
                className="text-sm font-medium text-foreground"
                onClick={() => setMobileMenuOpen(false)}
              >
                AI Assistant
              </Link>
              <Link
                to="/cart"
                className="text-sm font-medium text-foreground"
                onClick={() => setMobileMenuOpen(false)}
              >
                Cart ({cartCount})
              </Link>
              {isAuthenticated ? (
                <Link
                  to="/wishlist"
                  className="text-sm font-medium text-foreground"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  Wishlist ({wishlistCount})
                </Link>
              ) : null}
              {isAuthenticated && user ? (
                <>
                  <Link
                    to="/account"
                    className="text-sm font-medium text-foreground"
                    onClick={() => setMobileMenuOpen(false)}
                  >
                    Account ({user.first_name})
                  </Link>
                  <Link
                    to="/account/profile"
                    className="text-sm font-medium text-foreground"
                    onClick={() => setMobileMenuOpen(false)}
                  >
                    Profile
                  </Link>
                  <Button
                    variant="outline"
                    size="sm"
                    className="justify-start"
                    onClick={() => void handleLogout()}
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>Sign out</span>
                  </Button>
                </>
              ) : (
                <div className="flex flex-col gap-2 pt-2">
                  <Button variant="outline" size="sm" asChild>
                    <Link to="/login" onClick={() => setMobileMenuOpen(false)}>
                      Sign in
                    </Link>
                  </Button>
                  <Button size="sm" asChild>
                    <Link to="/register" onClick={() => setMobileMenuOpen(false)}>
                      Create account
                    </Link>
                  </Button>
                </div>
              )}
            </nav>
          </div>
        ) : null}
      </header>

      <main id="main-content" className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>

      <AssistantEntryButton />

      <footer className="border-t border-border bg-card">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-6 px-4 py-8 text-xs text-muted-foreground sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <div className="space-y-1">
            <p className="font-semibold text-foreground">{appTitle}</p>
            <p>Production E-Commerce &amp; AI Support Platform</p>
          </div>
          <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-5">
            <Link to="/" className="hover:text-foreground">
              Home
            </Link>
            <Link to="/products" className="hover:text-foreground">
              Catalog
            </Link>
            <Link to="/products?is_featured=true" className="hover:text-foreground">
              Featured
            </Link>
            <Link to="/cart" className="hover:text-foreground">
              Cart
            </Link>
            {isAuthenticated ? (
              <Link to="/wishlist" className="hover:text-foreground">
                Wishlist
              </Link>
            ) : null}
            <Link to="/account" className="hover:text-foreground">
              Account
            </Link>
            {!isAuthenticated ? (
              <Link to="/login" className="hover:text-foreground">
                Sign in
              </Link>
            ) : null}
          </nav>
        </div>
      </footer>
    </div>
  );
}
