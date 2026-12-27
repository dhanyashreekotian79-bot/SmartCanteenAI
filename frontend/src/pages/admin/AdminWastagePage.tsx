import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { AnalyticsCard } from "@/components/admin/AnalyticsCard";
import { WastageBarChart } from "@/components/charts/FreshCharts";
import { DataTable, type DataTableColumn } from "@/components/shared/DataTable";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { adminApi, type WastageSummary } from "@/services/adminApi";
import { api } from "@/services/api";
import { formatCurrency } from "@/lib/utils";

type WasteRow = WastageSummary["items"][number];

export function AdminWastagePage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    food_item_id: "",
    quantity: "1",
    unit: "portions",
    reason: "OVER_PREP",
    notes: "",
  });

  const wastageQuery = useQuery({ queryKey: ["admin-wastage"], queryFn: () => adminApi.wastage() });
  const foodsQuery = useQuery({ queryKey: ["admin-menu-list"], queryFn: () => api.foodItems({ page_size: 100 }) });

  const logMutation = useMutation({
    mutationFn: () =>
      adminApi.logWastage({
        source_type: "FOOD_ITEM",
        food_item_id: Number(form.food_item_id || foodsQuery.data?.items[0]?.id),
        quantity: Number(form.quantity),
        unit: form.unit,
        reason: form.reason,
        notes: form.notes || undefined,
      }),
    onSuccess: () => {
      toast({ title: "Wastage recorded", variant: "success" });
      setOpen(false);
      void qc.invalidateQueries({ queryKey: ["admin-wastage"] });
      void qc.invalidateQueries({ queryKey: ["admin-dashboard"] });
    },
    onError: (err) => toast({ title: "Log failed", description: err.message, variant: "error" }),
  });

  const columns: DataTableColumn<WasteRow>[] = [
    { key: "date", header: "Date", render: (r) => <span className="tabular-nums text-xs">{r.logged_date}</span> },
    { key: "item", header: "Item", render: (r) => <span className="font-semibold text-forest">{r.item_name}</span> },
    { key: "qty", header: "Wasted Qty", render: (r) => <span className="tabular-nums">{Number(r.quantity)} {r.unit}</span> },
    { key: "reason", header: "Reason", render: (r) => <StatusBadge status={r.reason} /> },
    { key: "loss", header: "Est. Loss", render: (r) => <span className="font-bold text-danger tabular-nums">{formatCurrency(r.estimated_cost_loss)}</span> },
    { key: "by", header: "Recorded By", render: (r) => <span className="text-xs text-charcoal-muted">{r.logged_by_name}</span> },
  ];

  const data = wastageQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Food Wastage Tracking</h1>
          <p className="text-sm text-charcoal-muted">Quantify spoilage, expired stock, and over-preparation loss with live summaries.</p>
        </div>
        <Button onClick={() => setOpen(true)} className="rounded-full">
          <Plus className="h-4 w-4" />
          Log Wastage
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <AnalyticsCard title="Today Loss" value={formatCurrency(data?.daily_loss ?? 0)} subtitle={`${Number(data?.daily_quantity ?? 0)} units`} icon={Trash2} tone="amber" />
        <AnalyticsCard title="7-Day Loss" value={formatCurrency(data?.weekly_loss ?? 0)} subtitle={`${Number(data?.weekly_quantity ?? 0)} units`} icon={Trash2} tone="danger" />
      </div>

      {(data?.by_reason.length ?? 0) > 0 && (
        <Card>
          <CardHeader><CardTitle>Wastage Loss by Reason</CardTitle></CardHeader>
          <CardContent>
            <WastageBarChart data={data!.by_reason.map((b) => ({ reason: b.reason, loss: b.loss }))} />
          </CardContent>
        </Card>
      )}

      <DataTable columns={columns} rows={data?.items ?? []} emptyMessage="No wastage entries recorded." />

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Log Food Wastage</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>Food Item</Label>
              <Select value={form.food_item_id || String(foodsQuery.data?.items[0]?.id ?? "")} onValueChange={(v) => setForm({ ...form, food_item_id: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {(foodsQuery.data?.items ?? []).map((f) => <SelectItem key={f.id} value={String(f.id)}>{f.name}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-3 grid-cols-2">
              <div className="space-y-1"><Label>Quantity</Label><Input type="number" step="0.1" min="0.1" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} /></div>
              <div className="space-y-1"><Label>Unit</Label><Input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
            </div>
            <div className="space-y-1">
              <Label>Reason</Label>
              <Select value={form.reason} onValueChange={(v) => setForm({ ...form, reason: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="OVER_PREP">Over Preparation</SelectItem>
                  <SelectItem value="EXPIRED">Expired</SelectItem>
                  <SelectItem value="SPOILED">Spoiled</SelectItem>
                  <SelectItem value="DAMAGED">Damaged</SelectItem>
                  <SelectItem value="RETURNED">Returned</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1"><Label>Notes</Label><Input placeholder="Cause or observation" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button onClick={() => logMutation.mutate()} disabled={logMutation.isPending}>Save Entry</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
