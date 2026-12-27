import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus } from "lucide-react";
import { DataTable, type DataTableColumn } from "@/components/shared/DataTable";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { adminApi, type PreparationItem } from "@/services/adminApi";
import { api } from "@/services/api";

export function AdminPreparationPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [addOpen, setAddOpen] = useState(false);
  const [completeTarget, setCompleteTarget] = useState<PreparationItem | null>(null);
  const [actualQty, setActualQty] = useState("");
  const [remQty, setRemQty] = useState("0");
  const [form, setForm] = useState({
    food_item_id: "",
    batch_date: new Date().toISOString().slice(0, 10),
    meal_window: "LUNCH",
    planned_quantity: "30",
    notes: "",
  });

  const prepsQuery = useQuery({ queryKey: ["admin-preparations"], queryFn: () => adminApi.preparations() });
  const foodsQuery = useQuery({ queryKey: ["admin-menu-list"], queryFn: () => api.foodItems({ page_size: 100 }) });

  const createMutation = useMutation({
    mutationFn: () =>
      adminApi.createPreparation({
        food_item_id: Number(form.food_item_id || foodsQuery.data?.items[0]?.id),
        batch_date: form.batch_date,
        meal_window: form.meal_window,
        planned_quantity: Number(form.planned_quantity),
        notes: form.notes || undefined,
      }),
    onSuccess: () => {
      toast({ title: "Preparation batch scheduled", variant: "success" });
      setAddOpen(false);
      void qc.invalidateQueries({ queryKey: ["admin-preparations"] });
    },
    onError: (err) => toast({ title: "Error", description: err.message, variant: "error" }),
  });

  const completeMutation = useMutation({
    mutationFn: () =>
      adminApi.updatePreparation(completeTarget!.id, {
        status: "COMPLETED",
        actual_quantity: Number(actualQty),
        remaining_quantity: Number(remQty),
      }),
    onSuccess: () => {
      toast({ title: "Batch marked completed", variant: "success" });
      setCompleteTarget(null);
      void qc.invalidateQueries({ queryKey: ["admin-preparations"] });
    },
    onError: (err) => toast({ title: "Update failed", description: err.message, variant: "error" }),
  });

  const columns: DataTableColumn<PreparationItem>[] = [
    {
      key: "item",
      header: "Food Item",
      render: (r) => (
        <div>
          <p className="font-semibold text-forest">{r.food_item_name}</p>
          <p className="text-[11px] text-charcoal-subtle">{r.batch_date} · {r.meal_window}</p>
        </div>
      ),
    },
    { key: "pred", header: "Predicted / Orders", render: (r) => <span className="tabular-nums">{r.predicted_demand ?? "—"} / {r.current_orders}</span> },
    { key: "rec", header: "Recommended", render: (r) => <span className="font-semibold text-sage-dark tabular-nums">{r.recommended_quantity}</span> },
    { key: "plan", header: "Approved / Actual", render: (r) => <span className="tabular-nums font-bold">{r.planned_quantity} / {r.actual_quantity ?? "—"}</span> },
    { key: "rem", header: "Remaining", render: (r) => <span className="tabular-nums">{r.remaining_quantity}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "action",
      header: "Action",
      render: (r) =>
        r.status !== "COMPLETED" ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setCompleteTarget(r);
              setActualQty(String(r.planned_quantity));
              setRemQty("0");
            }}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Record Done
          </Button>
        ) : (
          <span className="text-xs text-charcoal-subtle">Logged</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Food Preparation Batches</h1>
          <p className="text-sm text-charcoal-muted">Compare demand forecasts against approved kitchen batches and actual cooked yields.</p>
        </div>
        <Button onClick={() => setAddOpen(true)} className="rounded-full">
          <Plus className="h-4 w-4" />
          Schedule Batch
        </Button>
      </div>

      <DataTable columns={columns} rows={prepsQuery.data ?? []} />

      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Schedule Preparation Batch</DialogTitle></DialogHeader>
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
              <div className="space-y-1"><Label>Date</Label><Input type="date" value={form.batch_date} onChange={(e) => setForm({ ...form, batch_date: e.target.value })} /></div>
              <div className="space-y-1">
                <Label>Window</Label>
                <Select value={form.meal_window} onValueChange={(v) => setForm({ ...form, meal_window: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="BREAKFAST">Breakfast</SelectItem>
                    <SelectItem value="LUNCH">Lunch</SelectItem>
                    <SelectItem value="SNACKS">Snacks</SelectItem>
                    <SelectItem value="DINNER">Dinner</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-1"><Label>Planned Quantity</Label><Input type="number" min="1" value={form.planned_quantity} onChange={(e) => setForm({ ...form, planned_quantity: e.target.value })} /></div>
            <div className="space-y-1"><Label>Notes</Label><Input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>Create Batch</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={completeTarget !== null} onOpenChange={(o) => !o && setCompleteTarget(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Complete — {completeTarget?.food_item_name}</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1"><Label>Actual Prepared Qty</Label><Input type="number" min="0" value={actualQty} onChange={(e) => setActualQty(e.target.value)} /></div>
            <div className="space-y-1"><Label>Remaining Unsold Qty</Label><Input type="number" min="0" value={remQty} onChange={(e) => setRemQty(e.target.value)} /></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCompleteTarget(null)}>Cancel</Button>
            <Button onClick={() => completeMutation.mutate()} disabled={completeMutation.isPending}>Save Completion</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
