import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bell,
  Clock,
  MessageSquareHeart,
  Search,
  Sparkles,
  Star,
  Store,
  UtensilsCrossed,
} from "lucide-react";
import { FoodCard } from "@/components/student/FoodCard";
import { FoodDetailModal } from "@/components/student/FoodDetailModal";
import { ErrorState, FoodCardSkeleton, StatCardSkeleton } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api, ApiError } from "@/services/api";
import { cn, formatCurrency, formatRelativeTime } from "@/lib/utils";
import type { FeedbackCategory } from "@/types/api";

const STATUS_DISPLAY: Record<string, string> = {
  PENDING: "Order placed",
  CONFIRMED: "Order accepted",
  PREPARING: "Preparing",
  READY: "Ready for pickup",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
};

const FEEDBACK_CATEGORIES: { value: FeedbackCategory; label: string }[] = [
  { value: "FOOD_QUALITY", label: "Food Quality" },
  { value: "SERVICE", label: "Service" },
  { value: "APP_EXPERIENCE", label: "App Experience" },
  { value: "SUGGESTION", label: "Suggestion" },
];

export function StudentDashboardPage() {
  const { user } = useAuth();
  const { addItem } = useCart();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [detailId, setDetailId] = useState<number | null>(null);
  const [fbRating, setFbRating] = useState(5);
  const [fbCategory, setFbCategory] = useState<FeedbackCategory>("FOOD_QUALITY");
  const [fbComment, setFbComment] = useState("");

  const myFeedbackQuery = useQuery({
    queryKey: ["my-general-feedback", user?.id],
    queryFn: () => api.myGeneralFeedback(5),
    enabled: Boolean(user),
  });

  const feedbackMutation = useMutation({
    mutationFn: () =>
      api.submitGeneralFeedback({
        rating: fbRating,
        category: fbCategory,
        comment: fbComment.trim() || undefined,
      }),
    onSuccess: () => {
      toast({
        title: "Feedback sent!",
        description: "Thank you — the canteen team can see your feedback now.",
        variant: "success",
      });
      setFbComment("");
      setFbRating(5);
      void queryClient.invalidateQueries({ queryKey: ["my-general-feedback"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-feedback"] });
    },
    onError: (err) => {
      toast({
        title: "Could not send feedback",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "error",
      });
    },
  });

  const dashQuery = useQuery({
    queryKey: ["student-dashboard", user?.id],
    queryFn: api.studentDashboard,
  });

  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: api.categories,
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    navigate(`/student/menu${qs}`);
  };

  if (dashQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCardSkeleton />
          <StatCardSkeleton />
          <StatCardSkeleton />
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <FoodCardSkeleton key={i} />
          ))}
        </div>
      </div>
    );
  }

  if (dashQuery.isError || !dashQuery.data) {
    return (
      <ErrorState
        message="Unable to load your dashboard right now."
        onRetry={() => void dashQuery.refetch()}
      />
    );
  }

  const data = dashQuery.data;

  return (
    <div className="space-y-8">
      {/* Welcome Banner + Search + Canteen Status */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-3xl bg-forest p-6 text-cream-light shadow-card sm:p-8"
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="ai-live">
                <Store className="h-3 w-3 text-amber-harvest" />
                Open {data.canteen_info.open_time}–{data.canteen_info.close_time}
              </Badge>
              <Badge variant="amber">
                <Clock className="h-3 w-3" />~{data.estimated_kitchen_wait_minutes} min est. wait
              </Badge>
            </div>
            <h1 className="font-display text-3xl font-extrabold sm:text-4xl">
              Welcome back, {user?.full_name.split(" ")[0] ?? "Student"}
            </h1>
            <p className="text-sm text-cream-light/80">
              Browse today&apos;s menu, track active orders, or ask our AI Guide for meal ideas.
            </p>
          </div>
          <Button asChild variant="accent" className="rounded-full">
            <Link to="/student/assistant">
              <Sparkles className="h-4 w-4" />
              Ask AI Assistant
            </Link>
          </Button>
        </div>

        <form onSubmit={handleSearch} className="mt-6 flex max-w-xl gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              placeholder="Search dosa, paneer, coffee, snacks…"
              className="h-11 rounded-full bg-white pl-10 text-charcoal"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary" className="h-11 rounded-full px-6">
            Find Food
          </Button>
        </form>
      </motion.section>

      {/* Quick Category Navigation */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {(categoriesQuery.data ?? []).map((cat) => (
          <Link
            key={cat.id}
            to={`/student/menu?category=${cat.id}`}
            className="shrink-0 rounded-full border border-cream-border bg-white px-4 py-2 text-sm font-semibold text-forest transition-all hover:border-forest hover:bg-forest hover:text-cream-light"
          >
            {cat.name}
          </Link>
        ))}
        <Link
          to="/student/notifications"
          className="ml-auto inline-flex shrink-0 items-center gap-1.5 rounded-full bg-amber-tint px-4 py-2 text-xs font-bold text-forest"
        >
          <Bell className="h-3.5 w-3.5 text-amber-deep" />
          {data.unread_notifications} unread alert(s)
        </Link>
      </div>

      {/* Active Current Orders */}
      {data.active_orders.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl font-extrabold text-forest">Current Orders</h2>
            <Link to="/student/orders" className="text-sm font-semibold text-forest hover:underline">
              Track all →
            </Link>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {data.active_orders.map((ord) => (
              <Link
                key={ord.id}
                to="/student/orders"
                className="flex flex-col gap-3 rounded-2xl border border-sage/40 bg-white p-5 shadow-panel transition-shadow hover:shadow-soft"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display text-base font-extrabold text-forest">{ord.order_number}</span>
                  <StatusBadge status={ord.status} />
                </div>
                <p className="text-xs text-charcoal-muted">
                  {ord.items.map((i) => `${i.quantity}× ${i.item_name_snapshot}`).join(", ")}
                </p>
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-sage-dark">
                    {STATUS_DISPLAY[ord.status] ?? ord.status}
                  </span>
                  <span className="font-bold text-forest tabular-nums">
                    {formatCurrency(ord.total_amount)} · {ord.pickup_slot.start_time.slice(0, 5)}–{ord.pickup_slot.end_time.slice(0, 5)}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Personalized Recommendations (real DB history + popularity) */}
      <section className="space-y-4">
        <div className="flex items-end justify-between gap-3">
          <div>
            <Badge variant="sage" className="mb-1.5">
              Picked for you
            </Badge>
            <h2 className="font-display text-2xl font-extrabold text-forest">Recommended for You</h2>
          </div>
          <Link to="/student/menu" className="text-sm font-semibold text-forest hover:underline">
            Explore full menu →
          </Link>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {data.recommended_items.map((item) => (
            <FoodCard
              key={item.id}
              item={item}
              onSelect={(f) => setDetailId(f.id)}
              onAdd={(f) => void addItem(f.id, f.name, 1)}
            />
          ))}
        </div>
      </section>

      {/* Popular Food & Daily Specials */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-2xl font-extrabold text-forest">Today&apos;s Popular &amp; Specials</h2>
          <Button asChild variant="outline" size="sm" className="rounded-full bg-white">
            <Link to="/student/menu">
              <UtensilsCrossed className="h-3.5 w-3.5" />
              All Dishes
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data.special_items.map((item) => (
            <FoodCard
              key={item.id}
              item={item}
              onSelect={(f) => setDetailId(f.id)}
              onAdd={(f) => void addItem(f.id, f.name, 1)}
            />
          ))}
        </div>
      </section>

      {/* Recent Order History */}
      {data.recent_orders.length > 0 && (
        <section className="rounded-2xl border border-cream-border bg-white p-5 shadow-panel">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-lg font-bold text-forest">Recent Order History</h3>
            <Link to="/student/orders" className="text-xs font-semibold text-forest hover:underline">
              View all ({data.total_orders_placed})
            </Link>
          </div>
          <div className="divide-y divide-cream-border/70">
            {data.recent_orders.slice(0, 4).map((ord) => (
              <div key={ord.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                <div>
                  <p className="font-semibold text-forest">{ord.order_number}</p>
                  <p className="text-xs text-charcoal-subtle">
                    {ord.items.map((i) => i.item_name_snapshot).join(", ")}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={ord.status} />
                  <span className="font-bold text-forest tabular-nums">{formatCurrency(ord.total_amount)}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Share Feedback Card */}
      <section className="rounded-3xl border border-cream-border bg-white p-6 shadow-panel">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-sage-tint text-forest">
              <MessageSquareHeart className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-display text-xl font-extrabold text-forest">Share Your Feedback</h2>
              <p className="text-xs text-charcoal-muted">
                Help us improve food quality, speed, and your canteen experience.
              </p>
            </div>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            feedbackMutation.mutate();
          }}
          className="mt-5 grid gap-5 lg:grid-cols-12"
        >
          <div className="space-y-4 lg:col-span-7">
            <div className="flex flex-wrap items-center gap-2">
              {FEEDBACK_CATEGORIES.map((cat) => (
                <button
                  key={cat.value}
                  type="button"
                  onClick={() => setFbCategory(cat.value)}
                  className={cn(
                    "rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors",
                    fbCategory === cat.value
                      ? "bg-forest text-cream-light"
                      : "border border-cream-border bg-cream-light/70 text-charcoal-muted hover:text-forest"
                  )}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-1.5">
              <span className="mr-2 text-xs font-semibold text-forest">Rating:</span>
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setFbRating(star)}
                  className="p-0.5 transition-transform hover:scale-110"
                  aria-label={`Rate ${star} stars`}
                >
                  <Star
                    className={cn(
                      "h-6 w-6",
                      star <= fbRating ? "fill-amber-harvest text-amber-harvest" : "text-cream-border"
                    )}
                  />
                </button>
              ))}
              <span className="ml-1.5 text-xs font-bold text-forest tabular-nums">{fbRating}/5</span>
            </div>

            <Textarea
              rows={3}
              maxLength={600}
              placeholder="Write a quick comment or suggestion (optional)…"
              value={fbComment}
              onChange={(e) => setFbComment(e.target.value)}
              className="bg-cream-light/40"
            />

            <Button type="submit" className="rounded-full px-6" disabled={feedbackMutation.isPending}>
              {feedbackMutation.isPending ? "Sending…" : "Submit Feedback"}
            </Button>
          </div>

          <div className="space-y-2.5 rounded-2xl border border-cream-border/80 bg-cream-light/60 p-4 lg:col-span-5">
            <p className="text-xs font-bold uppercase tracking-wider text-forest">Your Recent Feedback</p>
            {(myFeedbackQuery.data ?? []).length === 0 ? (
              <p className="py-4 text-xs text-charcoal-muted">
                You haven&apos;t sent feedback yet. Share a thought anytime!
              </p>
            ) : (
              <div className="space-y-2.5">
                {myFeedbackQuery.data?.slice(0, 3).map((item) => (
                  <div key={item.id} className="rounded-xl bg-white p-3 text-xs shadow-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-forest">
                        {item.category.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                      </span>
                      <span className="inline-flex items-center gap-0.5 font-bold text-amber-deep tabular-nums">
                        <Star className="h-3 w-3 fill-amber-harvest text-amber-harvest" />
                        {item.rating}/5
                      </span>
                    </div>
                    {item.comment && <p className="mt-1 text-charcoal-muted">{item.comment}</p>}
                    <p className="mt-1 text-[10px] text-charcoal-subtle">{formatRelativeTime(item.created_at)}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </form>
      </section>

      <FoodDetailModal foodItemId={detailId} open={detailId !== null} onOpenChange={(o) => !o && setDetailId(null)} />
    </div>
  );
}
