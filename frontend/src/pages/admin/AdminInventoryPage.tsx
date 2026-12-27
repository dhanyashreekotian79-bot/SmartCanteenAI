import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpDown, History, Plus, ShoppingCart } from "lucide-react";
import { DataTable, type DataTableColumn } from "@/components/shared/DataTable";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { adminApi, type IngredientDetailed } from "@/services/adminApi";
import { formatCurrency, formatRelativeTime } from "@/lib/utils";

export function AdminInventoryPage() {
  const { toast } = useToast();
  const qc = useQueryClient();

  const [adjustTarget, setAdjustTarget] = useState<IngredientDetailed | null>(null);
  const [adjustForm, setAdjustForm] = useState({ change_type: "RESTOCK", quantity: "", reason: "" });
  const [ledgerTarget, setLedgerTarget] = useState<IngredientDetailed | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [newIng, setNewIng] = useState({
    sku: "",
    name: "",
    unit: "kg",
    current_stock: "0",
    reorder_level: "5",
    max_stock: "30",
    unit_cost: "50",
    storage_info: "Dry Pantry",
  });

  const ingsQuery = useQuery({ queryKey: ["admin-ingredients"], queryFn: adminApi.ingredients });
  const suggestQuery = useQuery({ queryKey: ["restock-suggestions"], queryFn: adminApi.restockSuggestions });
  const txQuery = useQuery({
    queryKey: ["ingredient-tx", ledgerTarget?.id],
    queryFn: () => adminApi.ingredientTransactions(ledgerTarget!.id),
    enabled: ledgerTarget !== null,
  });

  const adjustMutation = useMutation({
    mutationFn: () =>
      adminApi.adjustIngredient(adjustTarget!.id, {
        change_type: adjustForm.change_type,
        quantity: Number(adjustForm.quantity),
        reason: adjustForm.reason.trim(),
      }),
    onSuccess: () => {
      toast({ title: "Stock updated & ledger recorded", variant: "success" });
      setAdjustTarget(null);
      setAdjustForm({ change_type: "RESTOCK", quantity: "", reason: "" });
      void qc.invalidateQueries({ queryKey: ["admin-ingredients"] });
      void qc.invalidateQueries({ queryKey: ["restock-suggestions"] });
      void qc.invalidateQueries({ queryKey: ["admin-dashboard"] });
    },
    onError: (err) => toast({ title: "Adjustment failed", description: err.message, variant: "error" }),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      adminApi.createIngredient({
        ...newIng,
        current_stock: Number(newIng.current_stock),
        reorder_level: Number(newIng.reorder_level),
        max_stock: Number(newIng.max_stock),
        unit_cost: Number(newIng.unit_cost),
      }),
    onSuccess: () => {
      toast({ title: "Ingredient added", variant: "success" });
      setAddOpen(false);
      void qc.invalidateQueries({ queryKey: ["admin-ingredients"] });
    },
    onError: (err) => toast({ title: "Create failed", description: err.message, variant: "error" }),
  });

  const columns: DataTableColumn<IngredientDetailed>[] = [
    {
      key: "name",
      header: "Ingredient",
      render: (r) => (
        <div>
          <p className="font-semibold text-forest">{r.name}</p>
          <p className="text-[11px] text-charcoal-subtle">{r.sku} · {r.supplier_name ?? "No supplier"}</p>
        </div>
      ),
    },
    {
      key: "stock",
      header: "On Hand / Min",
      render: (r) => (
        <span className="tabular-nums font-semibold">
          {Number(r.current_stock)} / {Number(r.reorder_level)} {r.unit}
        </span>
      ),
    },
    { key: "cost", header: "Unit Cost", render: (r) => <span className="tabular-nums">{formatCurrency(r.unit_cost)}</span> },
    { key: "expiry", header: "Expiry / Restocked", render: (r) => <span className="text-xs text-charcoal-muted">{r.expiry_date ?? "—"}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex gap-1.5">
          <Button size="sm" variant="outline" onClick={() => setAdjustTarget(r)}>
            <ArrowUpDown className="h-3.5 w-3.5" />
            Adjust
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setLedgerTarget(r)}>
            <History className="h-3.5 w-3.5" />
            Ledger
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Inventory &amp; Suppliers</h1>
          <p className="text-sm text-charcoal-muted">Atomic stock adjustments, supplier tracking, expiry monitoring, and ledger audit.</p>
        </div>
        <Button onClick={() => setAddOpen(true)} className="rounded-full">
          <Plus className="h-4 w-4" />
          Add Ingredient
        </Button>
      </div>

      {/* Restocking Suggestions */}
      {(suggestQuery.data?.length ?? 0) > 0 && (
        <Card className="border-amber-harvest/40 bg-amber-tint/40">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <ShoppingCart className="h-4 w-4 text-amber-deep" />
              Restocking Suggestions ({suggestQuery.data?.length})
            </CardTitle>
            <CardDescription>Computed live from ingredients at or below minimum stock.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {suggestQuery.data?.map((s) => (
              <div key={s.ingredient_id} className="rounded-xl border border-cream-border bg-white p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-forest">{s.name}</span>
                  <Badge variant="amber">{s.urgency}</Badge>
                </div>
                <p className="mt-1 text-charcoal-muted">
                  Order <strong className="tabular-nums">{Number(s.suggested_order_qty)} {s.unit}</strong> (~{formatCurrency(s.estimated_cost)})
                </p>
                <p className="mt-0.5 text-[11px] text-charcoal-subtle">{s.supplier_name ?? "Supplier unassigned"}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <DataTable columns={columns} rows={ingsQuery.data ?? []} />

      {/* Adjust Stock Modal */}
      <Dialog open={adjustTarget !== null} onOpenChange={(o) => !o && setAdjustTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Adjust Stock — {adjustTarget?.name}</DialogTitle>
            <DialogDescription>Current stock: {adjustTarget?.current_stock} {adjustTarget?.unit}</DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>Action</Label>
              <Select value={adjustForm.change_type} onValueChange={(v) => setAdjustForm({ ...adjustForm, change_type: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="RESTOCK">Restock / Purchase (+)</SelectItem>
                  <SelectItem value="MANUAL_ADD">Manual Add (+)</SelectItem>
                  <SelectItem value="MANUAL_DEDUCT">Manual Deduct (-)</SelectItem>
                  <SelectItem value="PREP_DEDUCTION">Prep Consumption (-)</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Quantity ({adjustTarget?.unit})</Label>
              <Input type="number" step="0.001" min="0.001" value={adjustForm.quantity} onChange={(e) => setAdjustForm({ ...adjustForm, quantity: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Reason (required)</Label>
              <Input placeholder="Supplier invoice # or usage note" value={adjustForm.reason} onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAdjustTarget(null)}>Cancel</Button>
            <Button disabled={!adjustForm.quantity || !adjustForm.reason.trim() || adjustMutation.isPending} onClick={() => adjustMutation.mutate()}>
              Commit Adjustment
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Transaction Ledger Modal */}
      <Dialog open={ledgerTarget !== null} onOpenChange={(o) => !o && setLedgerTarget(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Ledger — {ledgerTarget?.name}</DialogTitle>
            <DialogDescription>Immutable stock transaction history.</DialogDescription>
          </DialogHeader>
          <div className="max-h-72 divide-y divide-cream-border overflow-y-auto text-xs">
            {(txQuery.data ?? []).map((tx) => (
              <div key={tx.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-semibold text-forest">{tx.change_type}</p>
                  <p className="text-[11px] text-charcoal-subtle">{tx.reason ?? "—"} · {formatRelativeTime(tx.created_at)}</p>
                </div>
                <div className="text-right tabular-nums">
                  <p className={Number(tx.quantity_delta) >= 0 ? "font-bold text-sage-dark" : "font-bold text-danger"}>
                    {Number(tx.quantity_delta) >= 0 ? "+" : ""}{Number(tx.quantity_delta)}
                  </p>
                  <p className="text-[10px] text-charcoal-subtle">Bal: {Number(tx.stock_after)}</p>
                </div>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {/* Create Ingredient Modal */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Add New Ingredient</DialogTitle>
          </DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1"><Label>SKU</Label><Input placeholder="ING-XYZ-01" value={newIng.sku} onChange={(e) => setNewIng({ ...newIng, sku: e.target.value })} /></div>
            <div className="space-y-1"><Label>Name</Label><Input placeholder="Capsicum" value={newIng.name} onChange={(e) => setNewIng({ ...newIng, name: e.target.value })} /></div>
            <div className="space-y-1"><Label>Unit</Label><Input placeholder="kg" value={newIng.unit} onChange={(e) => setNewIng({ ...newIng, unit: e.target.value })} /></div>
            <div className="space-y-1"><Label>Unit Cost (₹)</Label><Input type="number" value={newIng.unit_cost} onChange={(e) => setNewIng({ ...newIng, unit_cost: e.target.value })} /></div>
            <div className="space-y-1"><Label>Opening Stock</Label><Input type="number" value={newIng.current_stock} onChange={(e) => setNewIng({ ...newIng, current_stock: e.target.value })} /></div>
            <div className="space-y-1"><Label>Min Reorder</Label><Input type="number" value={newIng.reorder_level} onChange={(e) => setNewIng({ ...newIng, reorder_level: e.target.value })} /></div>
            <div className="space-y-1"><Label>Max Capacity</Label><Input type="number" value={newIng.max_stock} onChange={(e) => setNewIng({ ...newIng, max_stock: e.target.value })} /></div>
            <div className="space-y-1"><Label>Storage</Label><Input value={newIng.storage_info} onChange={(e) => setNewIng({ ...newIng, storage_info: e.target.value })} /></div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>Create</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
