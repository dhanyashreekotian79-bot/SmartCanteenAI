import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bot,
  Database,
  Lock,
  Package,
  ShoppingBag,
  Users,
  Utensils,
} from "lucide-react";
import { AnalyticsCard } from "@/components/admin/AnalyticsCard";
import { InventoryLevelBar } from "@/components/admin/InventoryLevelBar";
import { DemandForecastChart, WastageBarChart } from "@/components/charts/FreshCharts";
import { DataTable, type DataTableColumn } from "@/components/shared/DataTable";
import { StatCardSkeleton } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";

// Clearly labeled design-system chart preview datasets until Phase 5/6 wire live analytics endpoints
const PREVIEW_DEMAND_SERIES = [
  { label: "8 AM", actual: 28, forecast: 30 },
  { label: "10 AM", actual: 18, forecast: 20 },
  { label: "12 PM", actual: 74, forecast: 70 },
  { label: "2 PM", actual: 46, forecast: 48 },
  { label: "4 PM", actual: 39, forecast: 36 },
  { label: "7 PM", actual: 52, forecast: 50 },
];

const PREVIEW_WASTAGE_SERIES = [
  { reason: "Over-prep", loss: 420 },
  { reason: "Expired", loss: 210 },
  { reason: "Spoiled", loss: 145 },
  { reason: "Damaged", loss: 90 },
];

interface PreviewRow {
  id: number;
  orderNo: string;
  slot: string;
  items: number;
  status: string;
}

const PREVIEW_ROWS: PreviewRow[] = [
  { id: 1, orderNo: "SC-SAMPLE-01", slot: "12:15–12:45", items: 3, status: "PREPARING" },
  { id: 2, orderNo: "SC-SAMPLE-02", slot: "12:45–13:15", items: 2, status: "READY" },
  { id: 3, orderNo: "SC-SAMPLE-03", slot: "12:45–13:15", items: 1, status: "CONFIRMED" },
];

export function AdminOverviewPreviewPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const overviewQuery = useQuery({
    queryKey: ["admin-overview"],
    queryFn: api.adminOverview,
    enabled: isAdmin,
  });

  const columns: DataTableColumn<PreviewRow>[] = [
    { key: "orderNo", header: "Order", render: (r) => <span className="font-semibold text-forest">{r.orderNo}</span> },
    { key: "slot", header: "Pickup Slot", render: (r) => <span className="tabular-nums">{r.slot}</span> },
    { key: "items", header: "Items", render: (r) => <span className="tabular-nums">{r.items}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="sage" className="mb-2">
            Admin Portal Shell · Phase 3
          </Badge>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">
            Operational Command Overview
          </h1>
          <p className="text-sm text-charcoal-muted">
            {isAdmin
              ? "Live database counts fetched from /api/v1/admin/overview."
              : "Sign in as ADMIN to display live database counts alongside the chart & table components."}
          </p>
        </div>
        <Button asChild variant="default" className="rounded-full">
          <Link to="/admin/ai-control">
            <Bot className="h-4 w-4" />
            AI Control Center
          </Link>
        </Button>
      </div>

      {/* Live DB KPI Row */}
      {isAdmin ? (
        overviewQuery.isLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <StatCardSkeleton key={i} />
            ))}
          </div>
        ) : overviewQuery.data ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <AnalyticsCard
              title="Food Items (Live DB)"
              value={overviewQuery.data.total_food_items}
              subtitle={`${overviewQuery.data.total_food_categories} categories`}
              icon={Utensils}
              tone="forest"
            />
            <AnalyticsCard
              title="Total Orders (Live DB)"
              value={overviewQuery.data.total_orders}
              subtitle="Seeded + live records"
              icon={ShoppingBag}
              tone="sage"
            />
            <AnalyticsCard
              title="Ingredients (Live DB)"
              value={overviewQuery.data.total_ingredients}
              subtitle={`${overviewQuery.data.total_suppliers} suppliers`}
              icon={Package}
              tone="amber"
            />
            <AnalyticsCard
              title="Registered Users (Live DB)"
              value={overviewQuery.data.total_users}
              subtitle={`${overviewQuery.data.total_students} students · ${overviewQuery.data.total_admins} admin`}
              icon={Users}
              tone="forest"
            />
          </div>
        ) : null
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-amber-harvest/40 bg-amber-tint p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white text-amber-deep shadow-soft">
              <Lock className="h-5 w-5" />
            </div>
            <div>
              <p className="font-display text-sm font-bold text-forest">Live Admin Metrics Protected by RBAC</p>
              <p className="text-xs text-charcoal-muted">
                Sign in with the demo administrator account to load live counts from SQLite.
              </p>
            </div>
          </div>
          <Button asChild size="sm">
            <Link to="/login">Sign in as Admin</Link>
          </Button>
        </div>
      )}

      {/* Design System Chart & Inventory Components */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0">
            <div>
              <CardTitle>Demand vs. Forecast Chart Component</CardTitle>
              <CardDescription>UI preview dataset · live ML series connects in Phase 6</CardDescription>
            </div>
            <Badge variant="cream">Component Preview</Badge>
          </CardHeader>
          <CardContent>
            <DemandForecastChart data={PREVIEW_DEMAND_SERIES} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Wastage Breakdown Component</CardTitle>
            <CardDescription>UI preview dataset · live logs connect in Phase 5</CardDescription>
          </CardHeader>
          <CardContent>
            <WastageBarChart data={PREVIEW_WASTAGE_SERIES} />
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Inventory Health Bars</CardTitle>
            <CardDescription>Visualizes stock level against reorder marker (component preview).</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <InventoryLevelBar
              name="Fresh Paneer"
              current={3.2}
              reorder={5}
              max={18}
              unit="kg"
              expiryLabel="Sample threshold alert"
            />
            <InventoryLevelBar
              name="Dosa Batter"
              current={4.5}
              reorder={6}
              max={25}
              unit="kg"
              expiryLabel="Reorder marker preview"
            />
            <InventoryLevelBar
              name="Basmati Rice"
              current={28}
              reorder={10}
              max={60}
              unit="kg"
              expiryLabel="Healthy stock buffer"
            />
          </CardContent>
        </Card>

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-lg font-bold text-forest">Data Table Component</h3>
            <Badge variant="cream">
              <Database className="h-3 w-3" />
              UI Preview
            </Badge>
          </div>
          <DataTable columns={columns} rows={PREVIEW_ROWS} />
        </div>
      </div>
    </div>
  );
}
