import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { CalendarClock, Minus, Plus, ShoppingBag, Trash2, Wallet, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api, ApiError } from "@/services/api";
import { cn, formatCurrency } from "@/lib/utils";

export function CartDrawer() {
  const { user } = useAuth();
  const { cart, drawerOpen, closeDrawer, updateItem, removeItem, clearCart, checkout, isCheckingOut } = useCart();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [notes, setNotes] = useState("");
  const [checkoutError, setCheckoutError] = useState<string | null>(null);

  const slotsQuery = useQuery({
    queryKey: ["pickup-slots"],
    queryFn: api.pickupSlots,
    enabled: drawerOpen && Boolean(user),
  });

  const handleCheckout = async () => {
    setCheckoutError(null);
    if (!selectedSlotId) {
      setCheckoutError("Please select an available pickup slot.");
      return;
    }
    try {
      const order = await checkout({
        pickup_slot_id: selectedSlotId,
        special_instructions: notes.trim() || undefined,
      });
      setNotes("");
      setSelectedSlotId(null);
      closeDrawer();
      toast({
        title: `Order ${order.order_number} placed!`,
        description: "Payment status: Pay at counter (pending confirmation).",
        variant: "success",
      });
      navigate("/student/orders");
    } catch (err) {
      setCheckoutError(err instanceof ApiError ? err.message : "Checkout failed. Please try again.");
    }
  };

  return (
    <AnimatePresence>
      {drawerOpen && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={closeDrawer}
            className="fixed inset-0 z-50 bg-forest-deep/50 backdrop-blur-[2px]"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 320, damping: 32 }}
            className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-cream-border bg-cream-light shadow-hover"
          >
            {/* Header */}
            <div className="flex items-center justify-between border-b border-cream-border bg-white px-5 py-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-forest text-amber-harvest">
                  <ShoppingBag className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="font-display text-base font-extrabold text-forest">Your Tray</h2>
                  <p className="text-xs text-charcoal-subtle tabular-nums">
                    {cart?.item_count ?? 0} item(s) selected
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={closeDrawer}
                className="rounded-lg p-2 text-charcoal-muted hover:bg-cream hover:text-forest"
                aria-label="Close tray"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Body */}
            {!user ? (
              <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
                <ShoppingBag className="mb-3 h-10 w-10 text-forest/30" />
                <p className="font-display text-base font-bold text-forest">Sign in to use your tray</p>
                <p className="mt-1 text-sm text-charcoal-muted">Your cart syncs securely with your student account.</p>
                <Button
                  className="mt-5 rounded-full"
                  onClick={() => {
                    closeDrawer();
                    navigate("/login");
                  }}
                >
                  Student Sign In
                </Button>
              </div>
            ) : !cart || cart.items.length === 0 ? (
              <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
                <ShoppingBag className="mb-3 h-10 w-10 text-forest/30" />
                <p className="font-display text-base font-bold text-forest">Your tray is empty</p>
                <p className="mt-1 text-sm text-charcoal-muted">Add fresh campus dishes from the menu to place an order.</p>
                <Button
                  variant="outline"
                  className="mt-5 rounded-full bg-white"
                  onClick={() => {
                    closeDrawer();
                    navigate("/student/menu");
                  }}
                >
                  Browse Menu
                </Button>
              </div>
            ) : (
              <>
                <div className="flex-1 space-y-5 overflow-y-auto p-5">
                  {/* Cart items */}
                  <div className="space-y-3">
                    {cart.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-start justify-between gap-3 rounded-2xl border border-cream-border bg-white p-3.5"
                      >
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-display text-sm font-bold text-forest">{item.name}</p>
                          <p className="mt-0.5 text-xs text-charcoal-subtle tabular-nums">
                            {formatCurrency(item.unit_price)} each
                          </p>
                          {!item.is_available && (
                            <p className="mt-1 text-[11px] font-semibold text-danger">Currently unavailable — remove to checkout</p>
                          )}
                          <div className="mt-2.5 inline-flex items-center gap-1 rounded-full border border-cream-border bg-cream-light p-0.5">
                            <button
                              type="button"
                              onClick={() => void updateItem(item.id, item.quantity - 1)}
                              className="flex h-6 w-6 items-center justify-center rounded-full text-forest hover:bg-white"
                              aria-label="Decrease quantity"
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </button>
                            <span className="w-6 text-center text-xs font-bold text-forest tabular-nums">
                              {item.quantity}
                            </span>
                            <button
                              type="button"
                              onClick={() => void updateItem(item.id, item.quantity + 1)}
                              className="flex h-6 w-6 items-center justify-center rounded-full text-forest hover:bg-white"
                              aria-label="Increase quantity"
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>

                        <div className="flex flex-col items-end gap-2">
                          <span className="font-display text-sm font-extrabold text-forest tabular-nums">
                            {formatCurrency(item.line_total)}
                          </span>
                          <button
                            type="button"
                            onClick={() => void removeItem(item.id)}
                            className="text-charcoal-subtle hover:text-danger"
                            aria-label="Remove item"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() => void clearCart()}
                      className="text-xs font-semibold text-charcoal-subtle hover:text-danger"
                    >
                      Clear all items
                    </button>
                  </div>

                  {/* Pickup Slot Selector */}
                  <div className="space-y-2.5 rounded-2xl border border-cream-border bg-white p-4">
                    <div className="flex items-center gap-2 text-sm font-bold text-forest">
                      <CalendarClock className="h-4 w-4 text-sage-dark" />
                      Choose Pickup Slot
                    </div>
                    {slotsQuery.isLoading ? (
                      <p className="text-xs text-charcoal-muted">Loading available slots…</p>
                    ) : !slotsQuery.data || slotsQuery.data.length === 0 ? (
                      <p className="text-xs text-danger">No open pickup slots available right now.</p>
                    ) : (
                      <div className="grid grid-cols-2 gap-2 max-h-40 overflow-y-auto pr-1">
                        {slotsQuery.data.slice(0, 8).map((slot) => {
                          const selected = selectedSlotId === slot.id;
                          return (
                            <button
                              key={slot.id}
                              type="button"
                              onClick={() => setSelectedSlotId(slot.id)}
                              className={cn(
                                "rounded-xl border px-2.5 py-2 text-left transition-all",
                                selected
                                  ? "border-forest bg-forest text-cream-light"
                                  : "border-cream-border bg-cream-light/60 text-charcoal hover:border-sage"
                              )}
                            >
                              <p className="text-xs font-bold tabular-nums">
                                {slot.start_time.slice(0, 5)}–{slot.end_time.slice(0, 5)}
                              </p>
                              <p
                                className={cn(
                                  "text-[10px]",
                                  selected ? "text-amber-harvest" : "text-charcoal-subtle"
                                )}
                              >
                                {slot.slot_date} · {slot.remaining_capacity} left
                              </p>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  {/* Special Instructions */}
                  <div className="space-y-1.5">
                    <Label htmlFor="checkout-notes">Special instructions (optional)</Label>
                    <Textarea
                      id="checkout-notes"
                      rows={2}
                      className="min-h-[64px]"
                      placeholder="Less spicy, extra chutney, etc."
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                  </div>

                  {/* Payment Note */}
                  <div className="flex items-start gap-2.5 rounded-xl border border-amber-harvest/40 bg-amber-tint p-3 text-xs text-forest">
                    <Wallet className="mt-0.5 h-4 w-4 shrink-0 text-amber-deep" />
                    <p>
                      <span className="font-bold">Pay at Counter (Cash/UPI on pickup).</span> Your order stays{" "}
                      <strong>PENDING</strong> payment confirmation until settled at the canteen counter.
                    </p>
                  </div>

                  {checkoutError && (
                    <div className="rounded-xl border border-danger/30 bg-danger-tint px-3.5 py-2.5 text-xs font-medium text-danger">
                      {checkoutError}
                    </div>
                  )}
                </div>

                {/* Totals Footer */}
                <div className="border-t border-cream-border bg-white p-5 space-y-3">
                  <div className="space-y-1.5 text-sm">
                    <div className="flex justify-between text-charcoal-muted">
                      <span>Subtotal</span>
                      <span className="tabular-nums">{formatCurrency(cart.subtotal_amount)}</span>
                    </div>
                    <div className="flex justify-between text-charcoal-muted">
                      <span>Tax ({Number(cart.tax_rate_percent)}%)</span>
                      <span className="tabular-nums">{formatCurrency(cart.tax_amount)}</span>
                    </div>
                    <div className="flex justify-between border-t border-cream-border pt-2 font-display text-base font-extrabold text-forest">
                      <span>Total</span>
                      <span className="tabular-nums">{formatCurrency(cart.total_amount)}</span>
                    </div>
                  </div>
                  <Button
                    size="lg"
                    className="w-full rounded-xl"
                    disabled={isCheckingOut || cart.items.some((i) => !i.is_available)}
                    onClick={() => void handleCheckout()}
                  >
                    {isCheckingOut ? "Placing Order…" : "Confirm Order · Pay at Counter"}
                  </Button>
                </div>
              </>
            )}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
