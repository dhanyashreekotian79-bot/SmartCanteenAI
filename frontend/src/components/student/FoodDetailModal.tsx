import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock, Flame, Minus, Plus, ShoppingBag, Star, UtensilsCrossed } from "lucide-react";
import { DietaryBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { useCart } from "@/context/CartContext";
import { api } from "@/services/api";
import { formatCurrency } from "@/lib/utils";

export function FoodDetailModal({
  foodItemId,
  open,
  onOpenChange,
}: {
  foodItemId: number | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { addItem, openDrawer } = useCart();
  const [qty, setQty] = useState(1);
  const [imgErr, setImgErr] = useState(false);

  const detailQuery = useQuery({
    queryKey: ["food-detail", foodItemId],
    queryFn: () => api.foodItemDetail(foodItemId!),
    enabled: open && foodItemId !== null,
  });

  const item = detailQuery.data;

  const handleAdd = async () => {
    if (!item) return;
    await addItem(item.id, item.name, qty);
    setQty(1);
    onOpenChange(false);
    openDrawer();
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl overflow-hidden p-0">
        {detailQuery.isLoading || !item ? (
          <div className="space-y-4 p-6">
            <Skeleton className="h-52 w-full rounded-xl" />
            <Skeleton className="h-6 w-2/3" />
            <Skeleton className="h-16 w-full" />
          </div>
        ) : (
          <div>
            <div className="relative aspect-[16/9] w-full overflow-hidden bg-forest">
              {item.image_url && !imgErr ? (
                <img
                  src={item.image_url}
                  alt={item.name}
                  onError={() => setImgErr(true)}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-forest to-sage/80 text-cream-light">
                  <UtensilsCrossed className="h-10 w-10 text-amber-harvest" />
                  <span className="mt-2 font-display text-sm font-semibold">{item.category?.name}</span>
                </div>
              )}
              <div className="absolute left-4 top-4 flex gap-2">
                <DietaryBadge type={item.dietary_type} />
                {item.is_special && <Badge variant="amber">Daily Special</Badge>}
              </div>
            </div>

            <div className="space-y-4 p-6">
              <DialogHeader>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <DialogTitle className="text-2xl">{item.name}</DialogTitle>
                    <DialogDescription className="mt-1">{item.description}</DialogDescription>
                  </div>
                  <span className="font-display text-2xl font-extrabold text-forest tabular-nums shrink-0">
                    {formatCurrency(item.price)}
                  </span>
                </div>
              </DialogHeader>

              <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-charcoal-muted">
                <span className="inline-flex items-center gap-1 rounded-full bg-cream px-3 py-1">
                  <Clock className="h-3.5 w-3.5 text-sage-dark" />~{item.prep_time_minutes} min prep
                </span>
                {item.calories != null && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-cream px-3 py-1 tabular-nums">
                    <Flame className="h-3.5 w-3.5 text-amber-deep" />
                    {item.calories} kcal
                  </span>
                )}
                <span className="inline-flex items-center gap-1 rounded-full bg-cream px-3 py-1 tabular-nums">
                  <Star className="h-3.5 w-3.5 fill-amber-harvest text-amber-harvest" />
                  {Number(item.avg_rating).toFixed(1)} ({item.rating_count})
                </span>
                {item.allergens && item.allergens !== "none" && (
                  <span className="rounded-full bg-amber-tint px-3 py-1 text-forest">
                    Allergens: {item.allergens}
                  </span>
                )}
              </div>

              {item.recipe_ingredients.length > 0 && (
                <div className="space-y-2 rounded-2xl border border-cream-border bg-cream-light/70 p-4">
                  <p className="text-xs font-bold uppercase tracking-wider text-forest">Key Ingredients</p>
                  <div className="flex flex-wrap gap-1.5">
                    {item.recipe_ingredients.map((ing) => (
                      <Badge key={ing.ingredient_id} variant="outline">
                        {ing.ingredient_name}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-cream-border pt-4">
                <div className="inline-flex items-center gap-2 rounded-full border border-cream-border bg-cream-light p-1">
                  <button
                    type="button"
                    onClick={() => setQty((q) => Math.max(1, q - 1))}
                    className="flex h-8 w-8 items-center justify-center rounded-full text-forest hover:bg-white"
                    aria-label="Decrease quantity"
                  >
                    <Minus className="h-4 w-4" />
                  </button>
                  <span className="w-8 text-center font-display text-sm font-bold text-forest tabular-nums">
                    {qty}
                  </span>
                  <button
                    type="button"
                    onClick={() => setQty((q) => Math.min(20, q + 1))}
                    className="flex h-8 w-8 items-center justify-center rounded-full text-forest hover:bg-white"
                    aria-label="Increase quantity"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>

                <Button
                  size="lg"
                  disabled={!item.is_available}
                  onClick={() => void handleAdd()}
                  className="flex-1 rounded-full"
                >
                  <ShoppingBag className="h-4 w-4" />
                  {item.is_available
                    ? `Add to Tray · ${formatCurrency(Number(item.price) * qty)}`
                    : "Currently Sold Out"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
