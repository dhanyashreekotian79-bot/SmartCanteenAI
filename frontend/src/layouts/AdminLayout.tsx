import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  ChefHat,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Settings,
  Sparkles,
  Trash2,
  Utensils,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { api, getStoredToken } from "@/services/api";
import { cn, getInitials } from "@/lib/utils";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

const ADMIN_NAV: { to: string; label: string; icon: typeof LayoutDashboard; end: boolean; phase?: string }[] = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/admin/menu", label: "Menu & Recipes", icon: Utensils, end: false },
  { to: "/admin/orders", label: "Order Queue", icon: ClipboardList, end: false },
  { to: "/admin/inventory", label: "Inventory", icon: Package, end: false },
  { to: "/admin/preparation", label: "Preparation", icon: ChefHat, end: false },
  { to: "/admin/wastage", label: "Food Wastage", icon: Trash2, end: false },
  { to: "/admin/reports", label: "Analytics", icon: BarChart3, end: false },
  { to: "/admin/ai-control", label: "AI Control Center", icon: Bot, end: false },
  { to: "/admin/recommendations", label: "AI Approvals", icon: Sparkles, end: false },
  { to: "/admin/notifications", label: "Notifications", icon: Bell, end: false },
  { to: "/admin/settings", label: "Settings", icon: Settings, end: false },
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const notifQuery = useQuery({
    queryKey: ["admin-notifications"],
    queryFn: () => api.notifications(false),
    enabled: user?.role === "ADMIN",
    refetchInterval: 25_000,
  });

  const agentStatusQuery = useQuery({
    queryKey: ["admin-sidebar-agent"],
    queryFn: async () => {
      const token = getStoredToken();
      const res = await fetch(`${API_BASE}/admin/agent/status`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) return null;
      return (await res.json()) as { scheduler_running: boolean; pending_approvals: number };
    },
    enabled: user?.role === "ADMIN",
    refetchInterval: 30_000,
  });

  const unreadAlerts = notifQuery.data?.unread_count ?? 0;
  const schedRunning = agentStatusQuery.data?.scheduler_running ?? false;

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-forest text-cream-light">
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
        <NavLink to="/admin" onClick={() => setDrawerOpen(false)}>
          <BrandLogo variant="light" />
        </NavLink>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          className="rounded-lg p-1 text-sage-light hover:bg-white/10 lg:hidden"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        <p className="px-3 pb-2 text-[10px] font-bold uppercase tracking-[0.16em] text-sage-light/80">
          Operations
        </p>
        {ADMIN_NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={() => setDrawerOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
                isActive
                  ? "bg-sage/25 text-white shadow-sm ring-1 ring-sage/35"
                  : "text-cream-light/75 hover:bg-white/5 hover:text-white"
              )
            }
          >
            <span className="flex items-center gap-3">
              <item.icon className="h-4 w-4 text-amber-harvest" />
              {item.label}
            </span>
            {item.phase && (
              <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold text-sage-light">
                {item.phase}
              </span>
            )}
          </NavLink>
        ))}
      </div>

      <div className="border-t border-white/10 p-4 space-y-3">
        <div className="flex items-center gap-2 rounded-xl bg-forest-deep/80 px-3 py-2.5 text-xs">
          <Activity className={cn("h-4 w-4 shrink-0", schedRunning ? "text-sage-light animate-pulse" : "text-amber-harvest")} />
          <span className="truncate text-cream-light/85">
            {schedRunning ? "Scheduler Active · Live" : "Agent Ready · Standby"}
          </span>
        </div>

        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-amber-harvest text-xs font-bold text-forest-deep">
              {user ? getInitials(user.full_name) : "AD"}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-white">{user?.full_name ?? "Admin Preview"}</p>
              <p className="truncate text-[10px] text-sage-light">{user?.role ?? "ADMIN"}</p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleLogout}
            className="h-8 w-8 text-sage-light hover:bg-white/10 hover:text-white"
            aria-label="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-surface-muted text-charcoal">
      {/* Desktop Command Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer Sidebar */}
      <AnimatePresence>
        {drawerOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setDrawerOpen(false)}
              className="fixed inset-0 z-40 bg-forest-deep/60 backdrop-blur-[2px] lg:hidden"
            />
            <motion.aside
              initial={{ x: -272 }}
              animate={{ x: 0 }}
              exit={{ x: -272 }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="fixed inset-y-0 left-0 z-50 w-64 lg:hidden"
            >
              {sidebarContent}
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-surface-border bg-white/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="rounded-lg p-2 text-forest hover:bg-cream lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <p className="font-display text-sm font-bold text-forest">Canteen Command Center</p>
              <p className="hidden text-xs text-charcoal-subtle sm:block">
                Fresh Intelligence Operations &amp; AI Governance
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="relative rounded-full"
              onClick={() => navigate("/admin/notifications")}
              aria-label="Admin notifications"
            >
              <Bell className="h-5 w-5 text-forest" />
              {unreadAlerts > 0 && (
                <span className="absolute right-1.5 top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-amber-harvest px-1 text-[10px] font-bold text-forest-deep tabular-nums">
                  {unreadAlerts}
                </span>
              )}
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate("/design-system")} className="rounded-full">
              Design System
            </Button>
            <Button variant="soft" size="sm" onClick={() => navigate("/student/menu")} className="rounded-full">
              Student View
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
