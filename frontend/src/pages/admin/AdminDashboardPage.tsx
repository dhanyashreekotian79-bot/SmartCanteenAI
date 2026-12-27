import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  ClipboardList,
  IndianRupee,
  Package,
  RefreshCw,
  Trash2,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnalyticsCard } from "@/components/admin/AnalyticsCard";
import { ErrorState, StatCardSkeleton } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { adminApi } from "@/services/adminApi";
import { formatCurrency, formatRelativeTime } from "@/lib/utils";

const PIE_COLORS = ["#173D30", "#6E9D72", "#E9A45B", "#8CB58F", "#B84A39", "#56665E"];

export function AdminDashboardPage() {
  const [targetDate, setTargetDate] = useState(() => new Date().toISOString().slice(0, 10));

  const query = useQuery({
    queryKey: ["admin-dashboard", targetDate],
    queryFn: () => adminApi.dashboard(targetDate),
    refetchInterval: 30_000,
  });

  if (query.isLoading) {
    return (
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      </div>
    );
  }

  if (query.isError || !query.data) {
    return (
      <ErrorState
        message={query.error instanceof Error ? query.error.message : "Failed to load admin dashboard."}
        onRetry={() => void query.refetch()}
      />
    );
  }

  const d = query.data;

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="sage" className="mb-1.5">
            Live SQLite Analytics
          </Badge>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">
            Operations Dashboard
          </h1>
          <p className="text-sm text-charcoal-muted">
            Every metric, chart, and alert below is calculated live from database records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="h-9 w-40 bg-white text-xs"
          />
          <Button variant="outline" size="sm" onClick={() => void query.refetch()} className="bg-white">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <AnalyticsCard
          title="Sales Today"
          value={formatCurrency(d.sales_today)}
          subtitle={`${d.orders_today} order(s) placed`}
          icon={IndianRupee}
          tone="forest"
        />
        <AnalyticsCard
          title="Active Pipeline"
          value={d.pending_orders + d.accepted_orders + d.preparing_orders + d.ready_orders}
          subtitle={`${d.pending_orders} pending · ${d.accepted_orders} accepted`}
          icon={ClipboardList}
          tone="amber"
        />
        <AnalyticsCard
          title="Completed / Cancelled"
          value={`${d.completed_orders} / ${d.cancelled_orders}`}
          subtitle="All-time ledger"
          icon={CheckCircle2}
          tone="sage"
        />
        <AnalyticsCard
          title="Low Stock / Expiring"
          value={`${d.low_stock_count} / ${d.expiring_soon_count}`}
          subtitle="Needs attention"
          icon={Package}
          tone={d.low_stock_count > 0 ? "danger" : "sage"}
        />
        <AnalyticsCard
          title="Predicted Demand"
          value={d.predicted_demand_today.toFixed(0)}
          subtitle="Forecasted portions"
          icon={Activity}
          tone="forest"
        />
        <AnalyticsCard
          title="Food Wastage (7d)"
          value={formatCurrency(d.wastage_weekly_cost)}
          subtitle={`Today: ${formatCurrency(d.wastage_today_cost)}`}
          icon={Trash2}
          tone="amber"
        />
        <AnalyticsCard
          title="AI Agent Status"
          value={d.agent_status}
          subtitle={`${d.pending_ai_approvals} pending approvals`}
          icon={Bot}
          tone="sage"
        />
        <AnalyticsCard
          title="Low-Stock Alerts"
          value={d.low_stock_alerts.length}
          subtitle="Tracked ingredients"
          icon={AlertTriangle}
          tone={d.low_stock_alerts.length > 0 ? "amber" : "sage"}
        />
      </div>

      {/* Daily & Weekly Sales Charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Daily Sales (7 Days)</CardTitle>
            <CardDescription>Live non-cancelled order revenue by day.</CardDescription>
          </CardHeader>
          <CardContent className="h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={d.daily_sales_chart} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Area type="monotone" dataKey="sales" name="Sales (₹)" stroke="#173D30" fill="#6E9D72" fillOpacity={0.22} strokeWidth={2.4} />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Weekly Sales (4 Weeks)</CardTitle>
            <CardDescription>Rolling weekly revenue and order totals.</CardDescription>
          </CardHeader>
          <CardContent className="h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={d.weekly_sales_chart} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Bar dataKey="sales" name="Weekly Sales (₹)" fill="#173D30" radius={[8, 8, 0, 0]} maxBarSize={42} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Status Distribution, Popularity, Inventory, Wastage */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Order Status Distribution</CardTitle>
          </CardHeader>
          <CardContent className="h-[230px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={d.order_status_distribution} dataKey="count" nameKey="status" innerRadius={48} outerRadius={80} paddingAngle={2}>
                  {d.order_status_distribution.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Inventory Health</CardTitle>
          </CardHeader>
          <CardContent className="h-[230px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={d.inventory_status_chart} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                <XAxis dataKey="status" tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Bar dataKey="count" name="Ingredients" fill="#6E9D72" radius={[6, 6, 0, 0]} maxBarSize={36} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Food Wastage Loss (₹)</CardTitle>
          </CardHeader>
          <CardContent className="h-[230px]">
            {d.wastage_chart.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-charcoal-muted">
                No wastage logged yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.wastage_chart} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                  <XAxis dataKey="reason" tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "#56665E", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Bar dataKey="loss" name="Loss (₹)" fill="#E9A45B" radius={[6, 6, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Popularity, Low Stock Alerts & AI Recommendations */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Top &amp; Slow Items</CardTitle>
            <CardDescription>Computed from actual order_items volume.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div>
              <p className="mb-1.5 font-bold uppercase tracking-wider text-sage-dark">Most Popular</p>
              <div className="space-y-1.5">
                {d.most_popular_items.slice(0, 4).map((i) => (
                  <div key={i.id} className="flex justify-between rounded-lg bg-sage-tint/50 px-3 py-1.5">
                    <span className="truncate font-semibold text-forest">{i.name}</span>
                    <span className="tabular-nums font-bold text-forest">{i.units_sold} sold</span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1.5 font-bold uppercase tracking-wider text-amber-deep">Least Popular</p>
              <div className="space-y-1.5">
                {d.least_popular_items.slice(0, 3).map((i) => (
                  <div key={i.id} className="flex justify-between rounded-lg bg-amber-tint/60 px-3 py-1.5">
                    <span className="truncate font-medium text-charcoal">{i.name}</span>
                    <span className="tabular-nums font-semibold text-charcoal-muted">{i.units_sold} sold</span>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>AI Recommendations</CardTitle>
              <CardDescription>Live alerts &amp; staged proposals</CardDescription>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link to="/admin/inventory">Restock</Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {d.recommendations.length === 0 ? (
              <p className="text-xs text-charcoal-muted">All operational thresholds look healthy.</p>
            ) : (
              d.recommendations.map((rec) => (
                <div key={rec.id} className="rounded-xl border border-cream-border bg-cream-light/60 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-forest">{rec.title}</span>
                    <StatusBadge status={rec.priority} />
                  </div>
                  <p className="mt-1 text-[11px] text-charcoal-muted">{rec.rationale}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Activity</CardTitle>
            <CardDescription>Latest security &amp; operational audit trail.</CardDescription>
          </CardHeader>
          <CardContent className="divide-y divide-surface-border/70 text-xs">
            {d.recent_activity.slice(0, 6).map((a) => (
              <div key={a.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-semibold text-forest">{a.action}</p>
                  <p className="text-[11px] text-charcoal-subtle">
                    {a.entity} · {a.role}
                  </p>
                </div>
                <span className="shrink-0 text-[10px] text-charcoal-subtle">
                  {formatRelativeTime(a.created_at)}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
