import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, IndianRupee, ShoppingBag, Trash2, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnalyticsCard } from "@/components/admin/AnalyticsCard";
import { EmptyState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { adminApi } from "@/services/adminApi";
import { getStoredToken } from "@/services/api";
import { formatCurrency } from "@/lib/utils";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";
const PIE_COLORS = ["#173D30", "#6E9D72", "#E9A45B", "#8CB58F", "#B84A39"];

interface FullAnalytics {
  has_sales_data: boolean;
  has_prediction_data: boolean;
  summary: { total_orders: number; total_revenue: number; total_wastage_loss: number; avg_order_value: number };
  daily_sales: { label: string; sales: number; orders: number }[];
  weekly_sales: { label: string; sales: number; orders: number }[];
  monthly_sales: { label: string; sales: number; orders: number }[];
  peak_hours: { label: string; orders: number }[];
  popular_food: { name: string; units: number; revenue: number }[];
  least_popular_food: { name: string; units: number; revenue: number }[];
  inventory_consumption: { ingredient: string; consumed: number }[];
  preparation_efficiency: { name: string; date: string; planned: number; actual: number; remaining: number }[];
  wastage_by_reason: { reason: string; loss: number }[];
  wastage_trend: { label: string; loss: number }[];
  prediction_comparison: { label: string; date: string; predicted: number; actual: number | null; model: string }[];
}

export function AdminReportsPage() {
  const { toast } = useToast();
  const today = new Date().toISOString().slice(0, 10);
  const thirtyAgo = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10);
  const [dateFrom, setDateFrom] = useState(thirtyAgo);
  const [dateTo, setDateTo] = useState(today);

  const query = useQuery({
    queryKey: ["full-analytics", dateFrom, dateTo],
    queryFn: async () => {
      const token = getStoredToken();
      const res = await fetch(`${API_BASE}/admin/analytics/full?date_from=${dateFrom}&date_to=${dateTo}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error("Failed to fetch analytics");
      return (await res.json()) as FullAnalytics;
    },
  });

  const downloadCsv = async (type: string) => {
    try {
      if (type === "preparation") {
        const token = getStoredToken();
        const res = await fetch(`${API_BASE}/admin/analytics/export/preparation?date_from=${dateFrom}&date_to=${dateTo}`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (!res.ok) throw new Error("Export failed");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `smartcanteen-preparation-${dateFrom}.csv`;
        a.click();
        URL.revokeObjectURL(url);
      } else {
        await adminApi.exportCsv(type, dateFrom, dateTo);
      }
      toast({ title: `Downloaded ${type}.csv`, variant: "success" });
    } catch {
      toast({ title: "Export failed", variant: "error" });
    }
  };

  const d = query.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="sage" className="mb-1.5">100% Database-Verified Recharts</Badge>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Analytics &amp; Reporting</h1>
          <p className="text-sm text-charcoal-muted">
            Actuals and AI predictions are strictly distinguished. Empty ranges never show fabricated figures.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Input type="date" className="h-9 w-36 bg-white text-xs" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <Input type="date" className="h-9 w-36 bg-white text-xs" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        </div>
      </div>

      {/* CSV Exports Bar */}
      <div className="flex flex-wrap gap-2">
        {["sales", "popularity", "peak_hours", "inventory", "wastage", "forecasts", "preparation"].map((t) => (
          <Button key={t} variant="outline" size="sm" className="bg-white rounded-full text-xs" onClick={() => void downloadCsv(t)}>
            <Download className="h-3.5 w-3.5" />
            {t.replace("_", " ")} CSV
          </Button>
        ))}
      </div>

      {/* Summary KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <AnalyticsCard title="Total Revenue" value={formatCurrency(d?.summary.total_revenue ?? 0)} icon={IndianRupee} tone="forest" />
        <AnalyticsCard title="Order Volume" value={d?.summary.total_orders ?? 0} icon={ShoppingBag} tone="sage" />
        <AnalyticsCard title="Avg Order Value" value={formatCurrency(d?.summary.avg_order_value ?? 0)} icon={TrendingUp} tone="forest" />
        <AnalyticsCard title="Wastage Loss" value={formatCurrency(d?.summary.total_wastage_loss ?? 0)} icon={Trash2} tone="amber" />
      </div>

      {!d?.has_sales_data ? (
        <EmptyState
          title="No orders recorded in this date range"
          description="Widen your date filter to view live sales, order volume, and peak-hour charts."
        />
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          {/* Daily Sales & Volume Line Chart */}
          <Card>
            <CardHeader>
              <CardTitle>Daily Sales &amp; Order Volume</CardTitle>
              <CardDescription>Line chart of non-cancelled orders.</CardDescription>
            </CardHeader>
            <CardContent className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={d.daily_sales} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#56665E" }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: "#56665E" }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="sales" name="Sales (₹)" stroke="#173D30" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="orders" name="Orders" stroke="#E9A45B" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Weekly & Monthly Sales */}
          <Card>
            <CardHeader>
              <CardTitle>Weekly &amp; Monthly Sales</CardTitle>
              <CardDescription>Aggregated ISO weeks ({d.weekly_sales.length}) · Months ({d.monthly_sales.length})</CardDescription>
            </CardHeader>
            <CardContent className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.weekly_sales} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#56665E" }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: "#56665E" }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Bar dataKey="sales" name="Weekly Sales (₹)" fill="#173D30" radius={[8, 8, 0, 0]} maxBarSize={48} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Peak Ordering Hours */}
          <Card>
            <CardHeader><CardTitle>Peak Ordering Periods</CardTitle></CardHeader>
            <CardContent className="h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.peak_hours}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Bar dataKey="orders" name="Orders" fill="#6E9D72" radius={[6, 6, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Popular Food */}
          <Card>
            <CardHeader><CardTitle>Most Popular Dishes</CardTitle></CardHeader>
            <CardContent className="h-[250px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.popular_food} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Bar dataKey="units" name="Units Sold" fill="#173D30" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Wastage Donut Chart */}
          <Card>
            <CardHeader><CardTitle>Food Wastage by Reason (₹)</CardTitle></CardHeader>
            <CardContent className="h-[250px]">
              {d.wastage_by_reason.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-charcoal-muted">No wastage recorded in range.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={d.wastage_by_reason} dataKey="loss" nameKey="reason" innerRadius={52} outerRadius={84} paddingAngle={2}>
                      {d.wastage_by_reason.map((_, idx) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>

          {/* Preparation Efficiency Comparison */}
          <Card>
            <CardHeader><CardTitle>Preparation Efficiency (Planned vs Actual)</CardTitle></CardHeader>
            <CardContent className="h-[250px]">
              {d.preparation_efficiency.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-charcoal-muted">No preparation batches recorded.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={d.preparation_efficiency}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="planned" name="Planned" fill="#173D30" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="actual" name="Actual" fill="#6E9D72" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="remaining" name="Remaining" fill="#E9A45B" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Demand Prediction vs Actual Comparison */}
      <Card>
        <CardHeader>
          <CardTitle>Demand Prediction Evaluation (Predicted vs Actual)</CardTitle>
          <CardDescription>
            AI forecasts are plotted separately from verified actual order quantities (null actuals remain blank).
          </CardDescription>
        </CardHeader>
        <CardContent className="h-[260px]">
          {!d?.has_prediction_data ? (
            <div className="flex h-full items-center justify-center text-sm text-charcoal-muted">
              No predictions stored yet for this date range. Run Demand Analysis in the AI Control Center.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={d.prediction_comparison}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="predicted" name="AI Predicted" fill="#6E9D72" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actual" name="Actual Sold" fill="#173D30" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
