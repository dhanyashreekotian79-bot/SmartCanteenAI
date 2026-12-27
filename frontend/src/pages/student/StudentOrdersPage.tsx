import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, RefreshCw, Star, XCircle } from "lucide-react";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { EmptyState, ErrorState } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useCart } from "@/context/CartContext";
import { api, ApiError } from "@/services/api";
import { cn, formatCurrency } from "@/lib/utils";
import type { Order } from "@/types/api";

const TIMELINE_STEPS = [
  { key: "PENDING", label: "Order placed" },
  { key: "CONFIRMED", label: "Order accepted" },
  { key: "PREPARING", label: "Preparing" },
  { key: "READY", label: "Ready for pickup" },
  { key: "COMPLETED", label: "Completed" },
];

function OrderTimeline({ status }: { status: Order["status"] }) {
  if (status === "CANCELLED") {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-danger/25 bg-danger-tint px-3.5 py-2 text-xs font-semibold text-danger">
        <XCircle className="h-4 w-4" />
        Order Cancelled
      </div>
    );
  }
  const activeIdx = TIMELINE_STEPS.findIndex((s) => s.key === status);
  return (
    <div className="grid grid-cols-5 gap-1.5">
      {TIMELINE_STEPS.map((step, idx) => {
        const done = idx <= activeIdx;
        return (
          <div key={step.key} className="space-y-1.5">
            <div className={cn("h-1.5 w-full rounded-full transition-colors", done ? "bg-sage" : "bg-cream-deep")} />
            <p
              className={cn(
                "text-[10px] font-semibold leading-tight",
                done ? "text-forest" : "text-charcoal-subtle"
              )}
            >
              {step.label}
            </p>
          </div>
        );
      })}
    </div>
  );
}

export function StudentOrdersPage() {
  const { toast } = useToast();
  const { openDrawer, refreshCart } = useCart();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState("ALL");
  const [cancelTarget, setCancelTarget] = useState<Order | null>(null);
  const [feedbackTarget, setFeedbackTarget] = useState<Order | null>(null);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");

  const ordersQuery = useQuery({
    queryKey: ["my-orders", tab],
    queryFn: () =>
      api.myOrders({
        status: tab === "ALL" || tab === "ACTIVE" ? undefined : tab,
        page_size: 30,
      }),
    refetchInterval: 15_000,
  });

  const cancelMutation = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => api.cancelOrder(id, reason),
    onSuccess: () => {
      toast({ title: "Order cancelled", description: "Stock and pickup slot have been restored.", variant: "info" });
      setCancelTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["my-orders"] });
      void queryClient.invalidateQueries({ queryKey: ["student-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (err) => {
      toast({
        title: "Could not cancel order",
        description: err instanceof ApiError ? err.message : "Try again.",
        variant: "error",
      });
    },
  });

  const reorderMutation = useMutation({
    mutationFn: (id: number) => api.reorder(id),
    onSuccess: (res) => {
      refreshCart();
      toast({
        title: `Added ${res.added_count} item(s) to tray`,
        description:
          res.skipped_items.length > 0 ? `Unavailable skipped: ${res.skipped_items.join(", ")}` : undefined,
        variant: "success",
      });
      openDrawer();
    },
    onError: (err) => {
      toast({ title: "Reorder failed", description: err instanceof ApiError ? err.message : "Try again.", variant: "error" });
    },
  });

  const feedbackMutation = useMutation({
    mutationFn: ({ id, rating: r, comment: c }: { id: number; rating: number; comment: string }) =>
      api.submitFeedback(id, { rating: r, comment: c || undefined }),
    onSuccess: () => {
      toast({ title: "Thank you for your feedback!", variant: "success" });
      setFeedbackTarget(null);
      setComment("");
      setRating(5);
      void queryClient.invalidateQueries({ queryKey: ["my-orders"] });
    },
    onError: (err) => {
      toast({
        title: "Feedback failed",
        description: err instanceof ApiError ? err.message : "Try again.",
        variant: "error",
      });
    },
  });

  const rawOrders = ordersQuery.data?.items ?? [];
  const orders =
    tab === "ACTIVE"
      ? rawOrders.filter((o) => ["PENDING", "CONFIRMED", "PREPARING", "READY"].includes(o.status))
      : rawOrders;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-forest">Orders &amp; Live Tracking</h1>
          <p className="text-sm text-charcoal-muted">
            Monitor order progress, reorder favorites, review cancellations, and rate completed meals.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void ordersQuery.refetch()} className="rounded-full bg-white">
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="flex-wrap">
          <TabsTrigger value="ALL">All Orders</TabsTrigger>
          <TabsTrigger value="ACTIVE">Active</TabsTrigger>
          <TabsTrigger value="COMPLETED">Completed</TabsTrigger>
          <TabsTrigger value="CANCELLED">Cancelled</TabsTrigger>
        </TabsList>
      </Tabs>

      {ordersQuery.isLoading ? (
        <div className="space-y-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-44 w-full rounded-2xl" />
          ))}
        </div>
      ) : ordersQuery.isError ? (
        <ErrorState
          message={ordersQuery.error instanceof Error ? ordersQuery.error.message : "Could not load orders."}
          onRetry={() => void ordersQuery.refetch()}
        />
      ) : orders.length === 0 ? (
        <EmptyState
          title="No orders in this view"
          description="Place an order from the fresh campus menu to see live tracking here."
        />
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const canCancel = order.status === "PENDING" && order.payment_status !== "PAID";
            return (
              <div
                key={order.id}
                className="space-y-4 rounded-2xl border border-cream-border bg-white p-5 shadow-panel"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-display text-lg font-extrabold text-forest">
                        {order.order_number}
                      </span>
                      <StatusBadge status={order.status} />
                      <Badge variant="outline">Payment: {order.payment_status}</Badge>
                    </div>
                    <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-charcoal-subtle">
                      <Clock className="h-3.5 w-3.5" />
                      Pickup {order.pickup_slot.slot_date} · {order.pickup_slot.start_time.slice(0, 5)}–
                      {order.pickup_slot.end_time.slice(0, 5)}
                    </p>
                  </div>
                  <span className="font-display text-xl font-extrabold text-forest tabular-nums">
                    {formatCurrency(order.total_amount)}
                  </span>
                </div>

                <OrderTimeline status={order.status} />

                <div className="space-y-1 rounded-xl bg-cream-light/70 p-3 text-xs">
                  {order.items.map((item) => (
                    <div key={item.id} className="flex justify-between">
                      <span>
                        <strong>{item.quantity}×</strong> {item.item_name_snapshot}
                      </span>
                      <span className="tabular-nums font-medium">{formatCurrency(item.line_total)}</span>
                    </div>
                  ))}
                  {order.cancellation_reason && (
                    <p className="pt-1.5 text-danger font-medium">Reason: {order.cancellation_reason}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-end gap-2">
                  {order.feedback ? (
                    <Badge variant="success">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Rated {order.feedback.rating}/5
                    </Badge>
                  ) : order.status === "COMPLETED" ? (
                    <Button
                      size="sm"
                      variant="accent"
                      className="rounded-full"
                      onClick={() => setFeedbackTarget(order)}
                    >
                      <Star className="h-3.5 w-3.5" />
                      Rate Order
                    </Button>
                  ) : null}

                  <Button
                    size="sm"
                    variant="outline"
                    className="rounded-full"
                    disabled={reorderMutation.isPending}
                    onClick={() => reorderMutation.mutate(order.id)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Reorder
                  </Button>

                  {canCancel && (
                    <Button
                      size="sm"
                      variant="destructive"
                      className="rounded-full"
                      onClick={() => setCancelTarget(order)}
                    >
                      Cancel Order
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        open={cancelTarget !== null}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        title={`Cancel ${cancelTarget?.order_number ?? "order"}?`}
        description="Pending pay-at-counter orders can be cancelled safely. Reserved pickup slots and ingredient stock will be restored."
        confirmLabel="Yes, Cancel Order"
        destructive
        loading={cancelMutation.isPending}
        onConfirm={() => {
          if (cancelTarget) {
            cancelMutation.mutate({ id: cancelTarget.id, reason: "Cancelled by student" });
          }
        }}
      />

      <Dialog open={feedbackTarget !== null} onOpenChange={(open) => !open && setFeedbackTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Rate {feedbackTarget?.order_number}</DialogTitle>
            <DialogDescription>Share how fresh and timely your meal was to help improve the canteen.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div className="flex items-center gap-2">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRating(star)}
                  className="p-1 transition-transform hover:scale-110"
                  aria-label={`Rate ${star} stars`}
                >
                  <Star
                    className={cn(
                      "h-7 w-7",
                      star <= rating ? "fill-amber-harvest text-amber-harvest" : "text-cream-border"
                    )}
                  />
                </button>
              ))}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="fb-comment">Comment (optional)</Label>
              <Textarea
                id="fb-comment"
                placeholder="Freshly cooked, quick pickup…"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setFeedbackTarget(null)}>
              Cancel
            </Button>
            <Button
              disabled={feedbackMutation.isPending}
              onClick={() => {
                if (feedbackTarget) {
                  feedbackMutation.mutate({ id: feedbackTarget.id, rating, comment });
                }
              }}
            >
              Submit Feedback
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
