import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bell,
  Clock,
  Home,
  LogOut,
  Menu,
  ShoppingBag,
  Sparkles,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { CartDrawer } from "@/components/student/CartDrawer";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api } from "@/services/api";
import { cn, getInitials } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/student", label: "Dashboard", icon: Home, end: true },
  { to: "/student/menu", label: "Menu", icon: UtensilsCrossed, end: false },
  { to: "/student/orders", label: "Orders", icon: Clock, end: false },
  { to: "/student/assistant", label: "AI Guide", icon: Sparkles, end: false },
];

export function StudentLayout() {
  const { user, logout } = useAuth();
  const { cartCount, openDrawer } = useCart();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const notifQuery = useQuery({
    queryKey: ["notifications", user?.id],
    queryFn: () => api.notifications(false),
    enabled: Boolean(user),
    refetchInterval: 30_000,
  });
  const unreadCount = notifQuery.data?.unread_count ?? 0;

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-cream editorial-grain text-charcoal flex flex-col">
      <header className="sticky top-0 z-40 border-b border-cream-border/80 bg-cream/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <NavLink to={user ? "/student" : "/"} className="shrink-0">
            <BrandLogo />
          </NavLink>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Student Navigation">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition-all",
                    isActive
                      ? "bg-forest text-cream-light shadow-soft"
                      : "text-charcoal-muted hover:bg-cream-deep/70 hover:text-forest"
                  )
                }
              >
                <item.icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="relative rounded-full"
              onClick={() => navigate("/student/notifications")}
              aria-label="Notifications"
            >
              <Bell className="h-5 w-5 text-forest" />
              {unreadCount > 0 && (
                <span className="absolute right-1.5 top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-amber-harvest px-1 text-[10px] font-bold text-forest-deep tabular-nums ring-2 ring-cream">
                  {unreadCount}
                </span>
              )}
            </Button>

            <Button
              variant="outline"
              size="sm"
              className="relative rounded-full border-forest/15 bg-white px-3.5"
              onClick={openDrawer}
            >
              <ShoppingBag className="h-4 w-4 text-forest" />
              <span className="hidden sm:inline">Tray</span>
              <span className="rounded-full bg-amber-harvest px-1.5 py-0.5 text-[11px] font-bold text-forest-deep tabular-nums">
                {cartCount}
              </span>
            </Button>

            {user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    className="flex h-9 w-9 items-center justify-center rounded-full bg-forest text-xs font-bold text-cream-light ring-2 ring-white transition-transform hover:scale-105"
                    aria-label="Account menu"
                  >
                    {getInitials(user.full_name)}
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuLabel>{user.full_name}</DropdownMenuLabel>
                  <DropdownMenuLabel className="py-0 text-[11px] font-normal normal-case tracking-normal text-charcoal-subtle">
                    {user.email}
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => navigate("/")}>Landing Page</DropdownMenuItem>
                  <DropdownMenuItem onClick={() => navigate("/student/notifications")}>
                    Notifications ({unreadCount})
                  </DropdownMenuItem>
                  {user.role === "ADMIN" && (
                    <DropdownMenuItem onClick={() => navigate("/admin")}>Open Admin Portal</DropdownMenuItem>
                  )}
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={handleLogout} className="text-danger focus:text-danger">
                    <LogOut className="h-4 w-4" />
                    Sign out
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <Button size="sm" onClick={() => navigate("/login")} className="rounded-full">
                Sign in
              </Button>
            )}

            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              className="rounded-lg p-2 text-forest hover:bg-cream-deep md:hidden"
              aria-label="Toggle menu"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        <AnimatePresence>
          {mobileOpen && (
            <motion.nav
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="overflow-hidden border-t border-cream-border bg-cream-light md:hidden"
            >
              <div className="space-y-1 px-4 py-3">
                {NAV_ITEMS.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-xl px-4 py-2.5 text-sm font-semibold",
                        isActive ? "bg-forest text-cream-light" : "text-charcoal hover:bg-cream-deep"
                      )
                    }
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </NavLink>
                ))}
              </div>
            </motion.nav>
          )}
        </AnimatePresence>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 pb-24 pt-6 sm:px-6 md:pb-12 lg:px-8">
        <Outlet />
      </main>

      <CartDrawer />

      <nav
        className="fixed bottom-0 left-0 right-0 z-40 grid grid-cols-4 border-t border-cream-border bg-white/95 px-2 py-2 backdrop-blur-md md:hidden"
        aria-label="Mobile Student Navigation"
      >
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                "flex flex-col items-center gap-1 rounded-xl py-1.5 text-[11px] font-semibold transition-colors",
                isActive ? "text-forest bg-sage-tint/70" : "text-charcoal-subtle"
              )
            }
          >
            <item.icon className="h-4 w-4" />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
