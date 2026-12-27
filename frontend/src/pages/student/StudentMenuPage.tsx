import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal } from "lucide-react";
import { FoodCard } from "@/components/student/FoodCard";
import { FoodDetailModal } from "@/components/student/FoodDetailModal";
import { EmptyState, ErrorState, FoodCardSkeleton } from "@/components/shared/States";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useCart } from "@/context/CartContext";
import { api } from "@/services/api";
import { cn } from "@/lib/utils";

export function StudentMenuPage() {
  const { addItem } = useCart();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState(searchParams.get("search") ?? "");
  const [categoryId, setCategoryId] = useState<number | undefined>(() => {
    const p = Number(searchParams.get("category"));
    return Number.isInteger(p) && p > 0 ? p : undefined;
  });
  const [dietary, setDietary] = useState<string | undefined>(undefined);
  const [priceCap, setPriceCap] = useState<number | undefined>(undefined);
  const [availableOnly, setAvailableOnly] = useState(false);
  const [sortOption, setSortOption] = useState("rating_desc");
  const [page, setPage] = useState(1);
  const [detailId, setDetailId] = useState<number | null>(null);

  useEffect(() => {
    const cat = Number(searchParams.get("category"));
    if (Number.isInteger(cat) && cat > 0) {
      setCategoryId(cat);
      setPage(1);
    }
    const q = searchParams.get("search");
    if (q !== null) setSearch(q);
  }, [searchParams]);

  const [sortBy, sortDir] = sortOption.split("_");

  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: api.categories });

  const foodsQuery = useQuery({
    queryKey: ["menu-items", { search, categoryId, dietary, priceCap, availableOnly, sortBy, sortDir, page }],
    queryFn: () =>
      api.foodItems({
        search: search || undefined,
        category_id: categoryId,
        dietary_type: dietary,
        max_price: priceCap,
        available_only: availableOnly,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 9,
      }),
  });

  const resetFilters = () => {
    setSearch("");
    setCategoryId(undefined);
    setDietary(undefined);
    setPriceCap(undefined);
    setAvailableOnly(false);
    setSortOption("rating_desc");
    setPage(1);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-forest">Fresh Campus Menu</h1>
          <p className="text-sm text-charcoal-muted">
            Filter live dishes by category, dietary preference, budget, and preparation time.
          </p>
        </div>
        <span className="text-xs font-semibold text-charcoal-subtle tabular-nums">
          {foodsQuery.data?.total ?? 0} dish(es) found
        </span>
      </div>

      {/* Filter Control Bar */}
      <div className="space-y-4 rounded-2xl border border-cream-border bg-white p-4 shadow-panel">
        <div className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              placeholder="Search dishes or descriptions…"
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div className="md:col-span-3">
            <Select
              value={priceCap ? String(priceCap) : "all"}
              onValueChange={(val) => {
                setPriceCap(val === "all" ? undefined : Number(val));
                setPage(1);
              }}
            >
              <SelectTrigger>
                <SelectValue placeholder="Any price" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Any price</SelectItem>
                <SelectItem value="50">Under ₹50</SelectItem>
                <SelectItem value="100">Under ₹100</SelectItem>
                <SelectItem value="150">Under ₹150</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="md:col-span-2">
            <Select
              value={sortOption}
              onValueChange={(val) => {
                setSortOption(val);
                setPage(1);
              }}
            >
              <SelectTrigger>
                <SelectValue placeholder="Sort" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="rating_desc">Top Rated</SelectItem>
                <SelectItem value="price_asc">Price: Low–High</SelectItem>
                <SelectItem value="price_desc">Price: High–Low</SelectItem>
                <SelectItem value="prep_time_asc">Fastest Prep</SelectItem>
                <SelectItem value="name_asc">Name: A–Z</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-cream-border px-3 text-xs font-semibold text-forest md:col-span-2">
            <input
              type="checkbox"
              checked={availableOnly}
              onChange={(e) => {
                setAvailableOnly(e.target.checked);
                setPage(1);
              }}
              className="h-4 w-4 accent-forest"
            />
            In stock only
          </label>
        </div>

        {/* Category + Dietary Pills */}
        <div className="flex flex-col gap-3 border-t border-cream-border/70 pt-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
            <button
              type="button"
              onClick={() => {
                setCategoryId(undefined);
                setPage(1);
              }}
              className={cn(
                "shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all",
                categoryId === undefined
                  ? "bg-forest text-cream-light"
                  : "bg-cream-deep/70 text-charcoal-muted hover:text-forest"
              )}
            >
              All
            </button>
            {categoriesQuery.data?.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => {
                  setCategoryId(cat.id);
                  setPage(1);
                }}
                className={cn(
                  "shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all",
                  categoryId === cat.id
                    ? "bg-forest text-cream-light"
                    : "bg-cream-deep/70 text-charcoal-muted hover:text-forest"
                )}
              >
                {cat.name}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
            <SlidersHorizontal className="mr-1 h-3.5 w-3.5 shrink-0 text-charcoal-subtle" />
            {[
              { label: "All", val: undefined },
              { label: "Veg", val: "VEG" },
              { label: "Vegan", val: "VEGAN" },
              { label: "Egg", val: "EGG" },
              { label: "Non-Veg", val: "NON_VEG" },
            ].map((d) => (
              <button
                key={d.label}
                type="button"
                onClick={() => {
                  setDietary(d.val);
                  setPage(1);
                }}
                className={cn(
                  "shrink-0 rounded-full px-3 py-1 text-xs font-semibold",
                  dietary === d.val ? "bg-sage text-white" : "border border-cream-border text-charcoal-muted"
                )}
              >
                {d.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Results Grid */}
      {foodsQuery.isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <FoodCardSkeleton key={i} />
          ))}
        </div>
      ) : foodsQuery.isError ? (
        <ErrorState
          message={foodsQuery.error instanceof Error ? foodsQuery.error.message : "Could not load menu items."}
          onRetry={() => void foodsQuery.refetch()}
        />
      ) : !foodsQuery.data || foodsQuery.data.items.length === 0 ? (
        <EmptyState
          title="No dishes match your filters"
          description="Try widening your price limit or resetting category and dietary tags."
          actionLabel="Reset filters"
          onAction={resetFilters}
        />
      ) : (
        <>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {foodsQuery.data.items.map((item) => (
              <FoodCard
                key={item.id}
                item={item}
                onSelect={(f) => setDetailId(f.id)}
                onAdd={(f) => void addItem(f.id, f.name, 1)}
              />
            ))}
          </div>

          {foodsQuery.data.total_pages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-4">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Button>
              <span className="text-xs font-semibold text-charcoal-muted tabular-nums">
                Page {page} of {foodsQuery.data.total_pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= foodsQuery.data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          )}
        </>
      )}

      <FoodDetailModal foodItemId={detailId} open={detailId !== null} onOpenChange={(o) => !o && setDetailId(null)} />
    </div>
  );
}
