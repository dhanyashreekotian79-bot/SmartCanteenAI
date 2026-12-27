import React, { createContext, useCallback, useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/components/ui/toast";
import { api, ApiError } from "@/services/api";
import type { Cart, Order } from "@/types/api";

interface CartContextValue {
  cart: Cart | null;
  cartCount: number;
  isLoading: boolean;
  drawerOpen: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
  addItem: (foodItemId: number, name: string, quantity?: number, notes?: string) => Promise<void>;
  updateItem: (cartItemId: number, quantity: number) => Promise<void>;
  removeItem: (cartItemId: number) => Promise<void>;
  clearCart: () => Promise<void>;
  checkout: (payload: { pickup_slot_id: number; special_instructions?: string }) => Promise<Order>;
  isCheckingOut: boolean;
  refreshCart: () => void;
}

const CartContext = createContext<CartContextValue | null>(null);

export function CartProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const cartQuery = useQuery({
    queryKey: ["cart", user?.id],
    queryFn: api.cart,
    enabled: Boolean(user),
  });

  const unreadQuery = useQuery({
    queryKey: ["notifications", user?.id],
    queryFn: () => api.notifications(false),
    enabled: Boolean(user),
  });
  void unreadQuery;

  const setCartCache = useCallback(
    (updated: Cart) => {
      queryClient.setQueryData(["cart", user?.id], updated);
    },
    [queryClient, user?.id]
  );

  const addMutation = useMutation({
    mutationFn: api.addToCart,
    onSuccess: (updated) => setCartCache(updated),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, quantity }: { id: number; quantity: number }) => api.updateCartItem(id, { quantity }),
    onSuccess: (updated) => setCartCache(updated),
  });

  const removeMutation = useMutation({
    mutationFn: api.removeCartItem,
    onSuccess: (updated) => setCartCache(updated),
  });

  const clearMutation = useMutation({
    mutationFn: api.clearCart,
    onSuccess: (updated) => setCartCache(updated),
  });

  const checkoutMutation = useMutation({
    mutationFn: (payload: { pickup_slot_id: number; special_instructions?: string }) =>
      api.checkout({ ...payload, payment_method: "PAY_AT_COUNTER" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["cart"] });
      void queryClient.invalidateQueries({ queryKey: ["my-orders"] });
      void queryClient.invalidateQueries({ queryKey: ["student-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      void queryClient.invalidateQueries({ queryKey: ["pickup-slots"] });
    },
  });

  const addItem = useCallback(
    async (foodItemId: number, name: string, quantity = 1, notes?: string) => {
      if (!user) {
        toast({
          title: "Please sign in first",
          description: "Log in with your student account to add items to your tray.",
          variant: "warning",
        });
        return;
      }
      try {
        await addMutation.mutateAsync({ food_item_id: foodItemId, quantity, notes });
        toast({ title: `Added ${name}`, description: `Added ${quantity} to your tray.`, variant: "success" });
      } catch (err) {
        toast({
          title: "Could not add item",
          description: err instanceof ApiError ? err.message : "Please try again.",
          variant: "error",
        });
      }
    },
    [addMutation, toast, user]
  );

  const updateItem = useCallback(
    async (cartItemId: number, quantity: number) => {
      try {
        await updateMutation.mutateAsync({ id: cartItemId, quantity });
      } catch (err) {
        toast({
          title: "Could not update quantity",
          description: err instanceof ApiError ? err.message : "Please try again.",
          variant: "error",
        });
      }
    },
    [toast, updateMutation]
  );

  const removeItem = useCallback(
    async (cartItemId: number) => {
      try {
        await removeMutation.mutateAsync(cartItemId);
      } catch (err) {
        toast({
          title: "Could not remove item",
          description: err instanceof ApiError ? err.message : "Please try again.",
          variant: "error",
        });
      }
    },
    [removeMutation, toast]
  );

  const clearCart = useCallback(async () => {
    try {
      await clearMutation.mutateAsync();
      toast({ title: "Tray cleared", variant: "info" });
    } catch {
      toast({ title: "Could not clear tray", variant: "error" });
    }
  }, [clearMutation, toast]);

  const checkout = useCallback(
    async (payload: { pickup_slot_id: number; special_instructions?: string }) => {
      return await checkoutMutation.mutateAsync(payload);
    },
    [checkoutMutation]
  );

  return (
    <CartContext.Provider
      value={{
        cart: cartQuery.data ?? null,
        cartCount: cartQuery.data?.item_count ?? 0,
        isLoading: cartQuery.isLoading,
        drawerOpen,
        openDrawer: () => setDrawerOpen(true),
        closeDrawer: () => setDrawerOpen(false),
        addItem,
        updateItem,
        removeItem,
        clearCart,
        checkout,
        isCheckingOut: checkoutMutation.isPending,
        refreshCart: () => void queryClient.invalidateQueries({ queryKey: ["cart"] }),
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used within CartProvider");
  return ctx;
}
