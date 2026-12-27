import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Plus, RefreshCw, Search } from "lucide-react";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { adminApi } from "@/services/adminApi";
import { api } from "@/services/api";
import { formatCurrency } from "@/lib/utils";
import type { Order } from "@/types/api";

const KANBAN_COLS = [
  { key: "PENDING", label: "Pending", next: "CONFIRMED", nextLabel: "Accept" },
  { key: "CONFIRMED", label: "Accepted", next: "PREPARING", nextLabel: "Start Prep" },
  { key: "PREPARING", label: "Preparing", next: "READY", nextLabel: "Mark Ready" },
  { key: "READY", label: "Ready", next: "COMPLETED", nextLabel: "Complete" },
  { key: "COMPLETED", label: "Completed", next: null, nextLabel: null },
];

export function AdminOrdersPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [cancelOrder, setCancelOrder] = useState<Order | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [slotModalOpen, setSlotModalOpen] = useState(false);
  const [slotForm, setSlotForm] = useState({
    slot_date: new Date().toISOString().slice(0, 10),
    start_time: "13:45",
    end_time: "14:15",
    meal_window: "LUNCH",
    max_capacity: "25",
  });

  const ordersQuery = useQuery({
    queryKey: ["admin-orders", search],
    queryFn: () => adminApi.orders({ search: search || undefined }),
    refetchInterval: 15_000,
  });

  const slotsQuery = useQuery({ queryKey: ["pickup-slots"], queryFn: api.pickupSlots });

  const transitionMutation = useMutation({
    mutationFn: ({ id, status, note }: { id: number; status: string; note?: string }) =>
      adminApi.updateOrderStatus(id, status, note, status === "COMPLETED"),
    onSuccess: (ord) => {
      toast({ title: `${ord.order_number} → ${ord.status}`, variant: "success" });
      setCancelOrder(null);
      setCancelReason("");
      void qc.invalidateQueries({ queryKey: ["admin-orders"] });
      void qc.invalidateQueries({ queryKey: ["admin-dashboard"] });
    },
    onError: (err) => toast({ title: "Transition failed", description: err.message, variant: "error" }),
  });

  const createSlotMutation = useMutation({
    mutationFn: () =>
      adminApi.createSlot({
        slot_date: slotForm.slot_date,
        start_time: `${slotForm.start_time}:00`,
        end_time: `${slotForm.end_time}:00`,
        meal_window: slotForm.meal_window,
        max_capacity: Number(slotForm.max_capacity),
      }),
    onSuccess: () => {
      toast({ title: "Pickup slot created", variant: "success" });
      setSlotModalOpen(false);
      void qc.invalidateQueries({ queryKey: ["pickup-slots"] });
    },
    onError: (err) => toast({ title: "Slot error", description: err.message, variant: "error" }),
  });

  const orders = ordersQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Order Queue (Kanban)</h1>
          <p className="text-sm text-charcoal-muted">Auto-refreshes every 15s. Paid orders require explicit confirmation &amp; reason before cancelling.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              placeholder="Search SC-…"
              className="h-9 w-44 bg-white pl-9 text-xs"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Button variant="outline" size="sm" onClick={() => setSlotModalOpen(true)} className="bg-white">
            <CalendarClock className="h-3.5 w-3.5" />
            Pickup Slots
          </Button>
          <Button variant="outline" size="sm" onClick={() => void ordersQuery.refetch()} className="bg-white">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Kanban Board */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        {KANBAN_COLS.map((col) => {
          const colOrders = orders.filter((o) => o.status === col.key);
          return (
            <div key={col.key} className="flex flex-col rounded-2xl border border-surface-border bg-white/80 p-3">
              <div className="mb-3 flex items-center justify-between px-1">
                <span className="font-display text-xs font-bold uppercase tracking-wider text-forest">
                  {col.label}
                </span>
                <Badge variant="cream" className="tabular-nums">{colOrders.length}</Badge>
              </div>
              <div className="space-y-2.5">
                {colOrders.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-cream-border p-4 text-center text-[11px] text-charcoal-subtle">
                    Empty
                  </p>
                ) : (
                  colOrders.map((ord) => (
                    <div key={ord.id} className="space-y-2 rounded-xl border border-cream-border bg-white p-3 shadow-panel">
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-display text-xs font-extrabold text-forest">{ord.order_number}</span>
                        <span className="text-xs font-bold text-forest tabular-nums">{formatCurrency(ord.total_amount)}</span>
                      </div>
                      <p className="text-[11px] leading-snug text-charcoal-muted">
                        {ord.items.map((i) => `${i.quantity}× ${i.item_name_snapshot}`).join(", ")}
                      </p>
                      <div className="flex items-center justify-between text-[10px] text-charcoal-subtle">
                        <span>{ord.pickup_slot.start_time.slice(0, 5)}–{ord.pickup_slot.end_time.slice(0, 5)}</span>
                        <StatusBadge status={ord.payment_status} className="px-1.5 py-0 text-[9px]" />
                      </div>
                      <div className="flex gap-1.5 pt-1">
                        {col.next && (
                          <Button
                            size="sm"
                            className="h-7 flex-1 text-[11px]"
                            disabled={transitionMutation.isPending}
                            onClick={() => transitionMutation.mutate({ id: ord.id, status: col.next! })}
                          >
                            {col.nextLabel}
                          </Button>
                        )}
                        {(ord.status === "PENDING" || ord.status === "CONFIRMED") && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 px-2 text-[11px] text-danger"
                            onClick={() => setCancelOrder(ord)}
                          >
                            Reject
                          </Button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Reject / Cancel with required reason */}
      <Dialog open={cancelOrder !== null} onOpenChange={(o) => !o && setCancelOrder(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Reject / Cancel {cancelOrder?.order_number}</DialogTitle>
            <DialogDescription>
              {cancelOrder?.payment_status === "PAID"
                ? "Warning: This order is marked PAID. Cancelling will record a REFUNDED status and restore stock."
                : "Reserved slot capacity and recipe ingredient stock will be restored atomically."}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label>Reason (required)</Label>
            <Textarea
              placeholder="e.g., Kitchen closing early, ingredient unavailable…"
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCancelOrder(null)}>Back</Button>
            <Button
              variant="destructive"
              disabled={!cancelReason.trim() || transitionMutation.isPending}
              onClick={() => cancelOrder && transitionMutation.mutate({ id: cancelOrder.id, status: "CANCELLED", note: cancelReason.trim() })}
            >
              Confirm Cancellation
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Pickup Slot Modal */}
      <Dialog open={slotModalOpen} onOpenChange={setSlotModalOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Manage Pickup Slots</DialogTitle>
            <DialogDescription>Create new time windows and monitor current reservations.</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1"><Label>Date</Label><Input type="date" value={slotForm.slot_date} onChange={(e) => setSlotForm({ ...slotForm, slot_date: e.target.value })} /></div>
            <div className="space-y-1">
              <Label>Window</Label>
              <Select value={slotForm.meal_window} onValueChange={(v) => setSlotForm({ ...slotForm, meal_window: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="BREAKFAST">Breakfast</SelectItem>
                  <SelectItem value="LUNCH">Lunch</SelectItem>
                  <SelectItem value="SNACKS">Snacks</SelectItem>
                  <SelectItem value="DINNER">Dinner</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1"><Label>Start</Label><Input type="time" value={slotForm.start_time} onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })} /></div>
            <div className="space-y-1"><Label>End</Label><Input type="time" value={slotForm.end_time} onChange={(e) => setSlotForm({ ...slotForm, end_time: e.target.value })} /></div>
            <div className="space-y-1 sm:col-span-2"><Label>Max Capacity</Label><Input type="number" min="1" value={slotForm.max_capacity} onChange={(e) => setSlotForm({ ...slotForm, max_capacity: e.target.value })} /></div>
          </div>
          <Button size="sm" onClick={() => createSlotMutation.mutate()} disabled={createSlotMutation.isPending}>
            <Plus className="h-3.5 w-3.5" />
            Add Slot
          </Button>
          <div className="max-h-40 space-y-1.5 overflow-y-auto border-t border-cream-border pt-3 text-xs">
            {(slotsQuery.data ?? []).map((s) => (
              <div key={s.id} className="flex justify-between rounded-lg bg-cream-light px-3 py-1.5">
                <span className="font-semibold text-forest">{s.slot_date} · {s.start_time.slice(0, 5)}–{s.end_time.slice(0, 5)} ({s.meal_window})</span>
                <span className="tabular-nums">{s.reserved_count}/{s.max_capacity} booked</span>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
