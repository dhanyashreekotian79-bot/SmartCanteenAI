import { useState } from "react";
import { motion } from "framer-motion";
import { Clock, Flame, Plus, Sparkles, Star, UtensilsCrossed } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DietaryBadge } from "@/components/shared/StatusBadges";
import { cn, formatCurrency } from "@/lib/utils";
import type { FoodItem } from "@/types/api";

const FALLBACK_GRADIENTS = [
  "from-forest/90 via-forest-mid/80 to-sage/75",
  "from-[#2D4F3E] via-[#486F54] to-[#6E9D72]",
  "from-[#3A4D39] via-[#597254] to-[#E9A45B]/80",
  "from-[#173D30] via-[#2C5F4B] to-[#8CB58F]",
];

export function FoodCard({
  item,
  onAdd,
  onSelect,
  className,
}: {
  item: FoodItem;
  onAdd?: (item: FoodItem) => void;
  onSelect?: (item: FoodItem) => void;
  className?: string;
}) {
  const [imgFailed, setImgFailed] = useState(false);
  const gradient = FALLBACK_GRADIENTS[item.id % FALLBACK_GRADIENTS.length];
  const hasImage = Boolean(item.image_url) && !imgFailed;

  return (
    <motion.article
      whileHover={{ y: -4 }}
      transition={{ duration: 0.22, ease: "easeOut" }}
      className={cn(
        "group flex flex-col overflow-hidden rounded-2xl border border-cream-border bg-white shadow-soft transition-shadow duration-300 hover:shadow-hover",
        className
      )}
    >
      {/* Editorial Visual Frame */}
      <button
        type="button"
        onClick={() => onSelect?.(item)}
        className="relative block aspect-[4/3] w-full overflow-hidden text-left focus:outline-none"
      >
        {hasImage ? (
          <img
            src={item.image_url ?? ""}
            alt={item.name}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        ) : (
          <div
            className={cn(
              "relative flex h-full w-full flex-col items-center justify-center bg-gradient-to-br p-6 text-cream-light",
              gradient
            )}
          >
            <div className="flex h-14 w-14 items-center justify-center rounded-full border border-white/25 bg-white/10 backdrop-blur-sm">
              <UtensilsCrossed className="h-6 w-6 text-amber-harvest" />
            </div>
            <span className="mt-3 text-center font-display text-sm font-bold tracking-tight text-white/95">
              {item.category?.name ?? "Fresh Kitchen"}
            </span>
          </div>
        )}

        {/* Top Badges */}
        <div className="absolute left-3 right-3 top-3 flex items-start justify-between gap-2">
          <DietaryBadge type={item.dietary_type} />
          {item.is_special ? (
            <Badge variant="amber" className="shadow-sm">
              <Sparkles className="h-3 w-3" />
              Special
            </Badge>
          ) : item.is_featured ? (
            <Badge variant="default" className="shadow-sm">
              Popular
            </Badge>
          ) : null}
        </div>

        {/* Rating pill */}
        <div className="absolute bottom-3 left-3 flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold text-forest shadow-sm backdrop-blur-sm tabular-nums">
          <Star className="h-3.5 w-3.5 fill-amber-harvest text-amber-harvest" />
          <span>{Number(item.avg_rating).toFixed(1)}</span>
          <span className="font-normal text-charcoal-subtle">({item.rating_count})</span>
        </div>

        {!item.is_available && (
          <div className="absolute inset-0 flex items-center justify-center bg-forest-deep/60 backdrop-blur-[2px]">
            <span className="rounded-full bg-white px-4 py-1.5 font-display text-xs font-bold uppercase tracking-wider text-forest">
              Sold Out
            </span>
          </div>
        )}
      </button>

      {/* Editorial Content */}
      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-center gap-3 text-[11px] font-medium text-charcoal-subtle">
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-sage-dark" />
            {item.prep_time_minutes} min
          </span>
          {item.calories != null && (
            <span className="inline-flex items-center gap-1 tabular-nums">
              <Flame className="h-3.5 w-3.5 text-amber-deep" />
              {item.calories} kcal
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => onSelect?.(item)}
          className="mt-1.5 text-left font-display text-base font-bold leading-snug text-forest transition-colors hover:text-sage-dark"
        >
          {item.name}
        </button>

        {item.description && (
          <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-charcoal-muted">{item.description}</p>
        )}

        <div className="mt-auto flex items-center justify-between gap-2 border-t border-cream-border/70 pt-3.5">
          <span className="font-display text-lg font-extrabold text-forest tabular-nums">
            {formatCurrency(item.price)}
          </span>
          <Button
            size="sm"
            variant={item.is_available ? "default" : "outline"}
            disabled={!item.is_available}
            onClick={() => onAdd?.(item)}
            className="rounded-full px-4"
          >
            <Plus className="h-3.5 w-3.5" />
            Add
          </Button>
        </div>
      </div>
    </motion.article>
  );
}
