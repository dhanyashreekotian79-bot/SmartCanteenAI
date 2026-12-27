import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Search, Sparkles } from "lucide-react";
import { FoodCard } from "@/components/student/FoodCard";
import { EmptyState, ErrorState, FoodCardSkeleton } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { api } from "@/services/api";
import { cn } from "@/lib/utils";

export function StudentPreviewPage() {
  const { toast } = useToast();
  const [searchParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [categoryId, setCategoryId] = useState<number | undefined>(() => {
    const param = searchParams.get("category");
    const parsed = param ? Number(param) : NaN;
    return Number.isInteger(parsed) && parsed > 0 ? parsed : undefined;
  });
  const [dietary, setDietary] = useState<string | undefined>(undefined);

  useEffect(() => {
    const param = searchParams.get("category");
    const parsed = param ? Number(param) : NaN;
    if (Number.isInteger(parsed) && parsed > 0) {
      setCategoryId(parsed);
    }
  }, [searchParams]);

  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: api.categories,
  });

  const foodsQuery = useQuery({
    queryKey: ["food-items", { search, categoryId, dietary }],
    queryFn: () =>
      api.foodItems({
        search: search || undefined,
        category_id: categoryId,
        dietary_type: dietary,
        page_size: 12,
      }),
  });

  const dietaryOptions = [
    { label: "All", value: undefined },
    { label: "Veg", value: "VEG" },
    { label: "Vegan", value: "VEGAN" },
    { label: "Egg", value: "EGG" },
    { label: "Non-Veg", value: "NON_VEG" },
  ];

  return (
    <div className="space-y-8">
      {/* Editorial Welcome Banner */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="overflow-hidden rounded-3xl border border-cream-border bg-white shadow-soft lg:grid lg:grid-cols-12"
      >
        <div className="flex flex-col justify-center space-y-4 p-7 sm:p-10 lg:col-span-7">
          <Badge variant="sage" className="w-fit">
            <Sparkles className="h-3.5 w-3.5 text-sage-dark" />
            Live Menu · Connected to FastAPI
          </Badge>
          <h1 className="font-display text-3xl font-extrabold leading-[1.12] text-forest sm:text-4xl">
            Freshly made campus meals, timed for your break.
          </h1>
          <p className="max-w-xl text-sm leading-relaxed text-charcoal-muted sm:text-base">
            Browse real menu items seeded in SQLite with our warm Fresh Intelligence editorial layout.
            Full cart checkout &amp; pickup slot booking land in Phase 4.
          </p>
          <div className="relative max-w-md pt-2">
            <Search className="absolute left-3.5 top-[calc(50%+4px)] h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              placeholder="Search dosa, thali, coffee, bowls..."
              className="h-11 rounded-full bg-cream-light pl-10"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>
        <div className="relative min-h-[220px] lg:col-span-5">
          <img
            src="/images/campus-veg-thali.jpg"
            alt="Campus Veg Thali"
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-forest-deep/35 via-transparent to-transparent" />
        </div>
      </motion.section>

      {/* Category & Dietary Filter Pills */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <button
            type="button"
            onClick={() => setCategoryId(undefined)}
            className={cn(
              "shrink-0 rounded-full px-4 py-2 text-sm font-semibold transition-all",
              categoryId === undefined
                ? "bg-forest text-cream-light shadow-soft"
                : "border border-cream-border bg-white text-charcoal-muted hover:text-forest"
            )}
          >
            All Items
          </button>
          {categoriesQuery.data?.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setCategoryId(cat.id)}
              className={cn(
                "shrink-0 rounded-full px-4 py-2 text-sm font-semibold transition-all",
                categoryId === cat.id
                  ? "bg-forest text-cream-light shadow-soft"
                  : "border border-cream-border bg-white text-charcoal-muted hover:text-forest"
              )}
            >
              {cat.name}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
          {dietaryOptions.map((opt) => (
            <button
              key={opt.label}
              type="button"
              onClick={() => setDietary(opt.value)}
              className={cn(
                "shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors",
                dietary === opt.value
                  ? "bg-sage text-white"
                  : "bg-cream-deep/80 text-charcoal-muted hover:bg-cream-deep"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Live Food Grid */}
      {foodsQuery.isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <FoodCardSkeleton key={idx} />
          ))}
        </div>
      ) : foodsQuery.isError ? (
        <ErrorState
          message={foodsQuery.error instanceof Error ? foodsQuery.error.message : "Failed to load menu."}
          onRetry={() => void foodsQuery.refetch()}
        />
      ) : !foodsQuery.data || foodsQuery.data.items.length === 0 ? (
        <EmptyState
          title="No dishes match these filters"
          description="Try resetting your category, search keyword, or dietary tag."
          actionLabel="Clear filters"
          onAction={() => {
            setSearch("");
            setCategoryId(undefined);
            setDietary(undefined);
          }}
        />
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {foodsQuery.data.items.map((item) => (
            <FoodCard
              key={item.id}
              item={item}
              onAdd={(food) =>
                toast({
                  title: `Preview: ${food.name}`,
                  description: "Persistent server-backed cart checkout arrives in Phase 4.",
                  variant: "info",
                })
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}
