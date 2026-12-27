import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Bot,
  CalendarClock,
  CheckCircle2,
  Coffee,
  Cookie,
  Leaf,
  Recycle,
  ShieldCheck,
  Sparkles,
  Sunrise,
  UtensilsCrossed,
  Zap,
} from "lucide-react";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { EmptyState, ErrorState, FoodCardSkeleton } from "@/components/shared/States";
import { FoodCard } from "@/components/student/FoodCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/components/ui/toast";
import { api } from "@/services/api";

const CATEGORY_ICON_MAP = {
  breakfast: Sunrise,
  lunch: UtensilsCrossed,
  snacks: Cookie,
  beverages: Coffee,
  specials: Sparkles,
};

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Browse Live Campus Menu",
    desc: "Filter fresh meals by category, dietary preference, calories, and real-time kitchen availability.",
    icon: UtensilsCrossed,
  },
  {
    step: "02",
    title: "Book Your Pickup Slot",
    desc: "Reserve a low-queue 15–30 minute window between lectures so your food is hot when you arrive.",
    icon: CalendarClock,
  },
  {
    step: "03",
    title: "Smart Kitchen Forecasting",
    desc: "Our AI manager translates pre-orders and historical demand into right-sized cooking batches.",
    icon: BarChart3,
  },
  {
    step: "04",
    title: "Skip Lines & Cut Waste",
    desc: "Track readiness live while campus kitchens reduce surplus preparation and expiring stock.",
    icon: Leaf,
  },
];

const ORDERING_BENEFITS = [
  "Real-time menu availability linked to kitchen recipes",
  "Capacity-managed pickup slots to eliminate midday queues",
  "Transparent allergens, nutrition, and preparation times",
  "Protected accounts with role-based security & audit trails",
];

export function LandingPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const categoriesQuery = useQuery({
    queryKey: ["landing-categories"],
    queryFn: api.categories,
  });

  const popularQuery = useQuery({
    queryKey: ["landing-popular"],
    queryFn: () => api.foodItems({ featured_only: true, available_only: true, page_size: 6 }),
  });

  return (
    <div className="min-h-screen bg-cream editorial-grain text-charcoal">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b border-cream-border/80 bg-cream/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link to="/">
            <BrandLogo />
          </Link>

          <nav className="hidden items-center gap-6 text-sm font-semibold text-charcoal-muted md:flex">
            <a href="#how-it-works" className="transition-colors hover:text-forest">
              How it Works
            </a>
            <a href="#popular" className="transition-colors hover:text-forest">
              Popular Food
            </a>
            <a href="#categories" className="transition-colors hover:text-forest">
              Categories
            </a>
            <a href="#intelligence" className="transition-colors hover:text-forest">
              AI &amp; Sustainability
            </a>
          </nav>

          <div className="flex items-center gap-2">
            {user ? (
              <Button
                size="sm"
                className="rounded-full"
                onClick={() => navigate(user.role === "ADMIN" ? "/admin" : "/student")}
              >
                Open Portal
                <ArrowRight className="h-4 w-4" />
              </Button>
            ) : (
              <>
                <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex rounded-full">
                  <Link to="/login">Login</Link>
                </Button>
                <Button asChild size="sm" className="rounded-full">
                  <Link to="/register">Register</Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        {/* 1. Hero Section */}
        <section className="mx-auto max-w-7xl px-4 pb-16 pt-8 sm:px-6 sm:pt-12 lg:px-8 lg:pb-20">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="space-y-6 lg:col-span-6"
            >
              <Badge variant="sage" className="px-3.5 py-1">
                <Sparkles className="h-3.5 w-3.5 text-sage-dark" />
                Fresh Intelligence · AI-Powered Campus Dining
              </Badge>

              <h1 className="font-display text-4xl font-extrabold leading-[1.06] tracking-tight text-forest sm:text-5xl lg:text-[3.4rem]">
                Your Campus Canteen,{" "}
                <span className="text-sage-dark">Intelligently Connected.</span>
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-charcoal-muted sm:text-lg">
                Pre-order freshly prepared meals with smart pickup slots, real-time kitchen availability,
                and an autonomous AI manager engineered to predict demand and cut daily food waste.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button asChild size="lg" className="rounded-full px-7">
                  <Link to="/student/menu">
                    <UtensilsCrossed className="h-4 w-4" />
                    Explore Menu
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
                <Button asChild size="lg" variant="outline" className="rounded-full bg-white px-6">
                  <Link to="/login">Student Login</Link>
                </Button>
                <Button asChild size="lg" variant="ghost" className="rounded-full px-5 text-forest">
                  <Link to="/register">Register</Link>
                </Button>
              </div>

              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs font-medium text-charcoal-subtle">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-sage-dark" />
                  Zero fake menus — live SQLite catalog
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-forest" />
                  Role-secured Student &amp; Admin portals
                </span>
              </div>
            </motion.div>

            {/* Editorial Photography Collage */}
            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5, delay: 0.08 }}
              className="relative grid grid-cols-12 gap-4 lg:col-span-6"
            >
              <div className="col-span-8 overflow-hidden rounded-3xl border border-cream-border bg-white shadow-card">
                <img
                  src="/images/campus-veg-thali.jpg"
                  alt="Fresh Campus Veg Thali plated in ceramic bowls"
                  className="aspect-[4/3] h-full w-full object-cover"
                />
              </div>
              <div className="col-span-4 flex flex-col gap-4">
                <div className="flex-1 overflow-hidden rounded-3xl border border-cream-border bg-white shadow-soft">
                  <img
                    src="/images/south-indian-filter-coffee.jpg"
                    alt="South Indian Filter Coffee brewed fresh"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="rounded-2xl bg-forest p-4 text-cream-light shadow-card">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-harvest">
                    <Bot className="h-3.5 w-3.5" />
                    SmartCanteen AI
                  </div>
                  <p className="mt-1.5 font-display text-sm font-bold leading-snug">
                    Forecasts demand before the rush begins.
                  </p>
                </div>
              </div>
            </motion.div>
          </div>
        </section>

        {/* 2. How SmartCanteen Works */}
        <section id="how-it-works" className="border-y border-cream-border bg-white/80 py-16">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <Badge variant="amber" className="mb-3">
                Seamless Flow
              </Badge>
              <h2 className="font-display text-3xl font-extrabold text-forest">
                How SmartCanteen Works
              </h2>
              <p className="mt-2 text-sm text-charcoal-muted sm:text-base">
                Connecting student convenience directly to sustainable kitchen operations.
              </p>
            </div>

            <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {HOW_IT_WORKS.map((item, idx) => (
                <motion.div
                  key={item.step}
                  initial={{ opacity: 0, y: 14 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.2 }}
                  transition={{ delay: idx * 0.06 }}
                  className="rounded-2xl border border-cream-border bg-cream-light/80 p-6 transition-shadow hover:shadow-soft"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest text-amber-harvest">
                      <item.icon className="h-5 w-5" />
                    </div>
                    <span className="font-display text-2xl font-extrabold text-forest/15 tabular-nums">
                      {item.step}
                    </span>
                  </div>
                  <h3 className="mt-4 font-display text-base font-bold text-forest">{item.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-charcoal-muted">{item.desc}</p>
                </motion.div>
              ))}
            </div>
          </div>
        </section>

        {/* 3. Today's Popular Food (Live DB) */}
        <section id="popular" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <Badge variant="sage" className="mb-2">
                Live Canteen Catalog
              </Badge>
              <h2 className="font-display text-3xl font-extrabold text-forest">
                Today&apos;s Popular Food
              </h2>
              <p className="mt-1 text-sm text-charcoal-muted">
                Featured dishes loaded live from the SmartCanteen AI database.
              </p>
            </div>
            <Button asChild variant="outline" className="rounded-full bg-white">
              <Link to="/student/menu">
                View Full Menu
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          </div>

          <div className="mt-8">
            {popularQuery.isLoading ? (
              <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {Array.from({ length: 3 }).map((_, i) => (
                  <FoodCardSkeleton key={i} />
                ))}
              </div>
            ) : popularQuery.isError ? (
              <ErrorState
                message="Start the FastAPI backend to view today's live featured campus dishes."
                onRetry={() => void popularQuery.refetch()}
              />
            ) : !popularQuery.data || popularQuery.data.items.length === 0 ? (
              <EmptyState
                title="No featured items right now"
                description="Browse our full menu for all available campus meals."
                actionLabel="Explore Menu"
                onAction={() => navigate("/student/menu")}
              />
            ) : (
              <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {popularQuery.data.items.map((item) => (
                  <FoodCard
                    key={item.id}
                    item={item}
                    onSelect={() => navigate("/student/menu")}
                    onAdd={() => {
                      if (!user) {
                        toast({
                          title: "Sign in to order",
                          description: "Create a student account or sign in to add items to your tray.",
                          variant: "info",
                        });
                        navigate("/login");
                      } else {
                        navigate("/student/menu");
                      }
                    }}
                  />
                ))}
              </div>
            )}
          </div>
        </section>

        {/* 4. Food Categories (Live DB) */}
        <section id="categories" className="border-y border-cream-border bg-cream-deep/45 py-16">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <h2 className="font-display text-3xl font-extrabold text-forest">Food Categories</h2>
            <p className="mt-1 text-sm text-charcoal-muted">
              From early-morning filter coffee to balanced lunch thalis and chef specials.
            </p>

            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {(categoriesQuery.data ?? []).map((cat) => {
                const Icon = CATEGORY_ICON_MAP[cat.slug as keyof typeof CATEGORY_ICON_MAP] ?? UtensilsCrossed;
                return (
                  <Link
                    key={cat.id}
                    to={`/student/menu?category=${cat.id}`}
                    className="group rounded-2xl border border-cream-border bg-white p-5 transition-all hover:-translate-y-1 hover:border-sage hover:shadow-card"
                  >
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sage-tint text-forest transition-colors group-hover:bg-forest group-hover:text-amber-harvest">
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="mt-4 font-display text-base font-bold text-forest">{cat.name}</h3>
                    <p className="mt-1 text-xs leading-relaxed text-charcoal-muted">
                      {cat.description ?? "Freshly prepared daily"}
                    </p>
                  </Link>
                );
              })}
              {categoriesQuery.isError && (
                <p className="col-span-full text-sm text-charcoal-muted">
                  Categories will appear once the backend API is running.
                </p>
              )}
            </div>
          </div>
        </section>

        {/* 5. Smart Ordering Benefits & AI Demand Management & Waste Reduction */}
        <section id="intelligence" className="mx-auto max-w-7xl space-y-8 px-4 py-16 sm:px-6 lg:px-8">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Smart Ordering Benefits */}
            <div className="rounded-3xl border border-cream-border bg-white p-7 shadow-soft lg:col-span-5">
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-sage-tint text-forest">
                <Zap className="h-5 w-5" />
              </div>
              <h2 className="mt-4 font-display text-2xl font-extrabold text-forest">
                Smart Ordering Benefits
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-charcoal-muted">
                Designed around busy lecture schedules so students spend breaks enjoying food, not
                waiting in line.
              </p>
              <ul className="mt-5 space-y-3">
                {ORDERING_BENEFITS.map((benefit) => (
                  <li key={benefit} className="flex items-start gap-2.5 text-sm text-charcoal">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage-dark" />
                    <span>{benefit}</span>
                  </li>
                ))}
              </ul>
            </div>

            {/* AI-Powered Demand Management */}
            <div className="ai-grid-bg flex flex-col justify-between rounded-3xl p-7 text-cream-light shadow-card sm:p-9 lg:col-span-7">
              <div className="space-y-4">
                <Badge variant="ai-live">
                  <Bot className="h-3.5 w-3.5 text-amber-harvest" />
                  SmartCanteen Intelligent Manager
                </Badge>
                <h2 className="font-display text-3xl font-extrabold leading-tight">
                  AI-Powered Demand Management
                </h2>
                <p className="max-w-xl text-sm leading-relaxed text-cream-light/80 sm:text-base">
                  Using historical order patterns, meal windows, and recipe linkages, the SmartCanteen
                  Intelligent Manager predicts upcoming dish demand, flags imminent low stock, detects
                  delayed orders, and proposes right-sized preparation batches — always requiring
                  administrator approval before committing consequential changes.
                </p>
              </div>
              <div className="mt-7 grid gap-3 sm:grid-cols-3">
                {[
                  { title: "Demand Forecast", desc: "Item & slot-level ML predictions" },
                  { title: "Tool Execution", desc: "Verified, audited Python tools" },
                  { title: "Human Governance", desc: "Admin approval gates on mutations" },
                ].map((card) => (
                  <div key={card.title} className="rounded-2xl border border-white/15 bg-white/5 p-4">
                    <p className="font-display text-sm font-bold text-amber-harvest">{card.title}</p>
                    <p className="mt-1 text-xs text-cream-light/75">{card.desc}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Food Waste Reduction & Sustainability */}
          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-3xl border border-cream-border bg-sage-tint/70 p-7">
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-white text-sage-dark shadow-soft">
                <Recycle className="h-5 w-5" />
              </div>
              <h3 className="mt-4 font-display text-2xl font-extrabold text-forest">
                Food Waste Reduction
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-charcoal-muted">
                Every spoiled, expired, or over-prepared batch is logged with its exact financial and
                quantity cost. The AI Waste Reduction module surfaces chronic over-prep patterns and
                suggests daily prep adjustments and near-expiry specials before food goes unused.
              </p>
            </div>

            <div className="rounded-3xl border border-amber-harvest/35 bg-amber-tint/75 p-7">
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-white text-amber-deep shadow-soft">
                <Leaf className="h-5 w-5" />
              </div>
              <h3 className="mt-4 font-display text-2xl font-extrabold text-forest">
                Sustainability at Campus Scale
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-charcoal-muted">
                Matching preparation batches to actual pickup demand lowers water, energy, and organic
                waste footprints every semester — turning daily campus dining into a measurable
                sustainability initiative.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-cream-border bg-forest text-cream-light">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-4 lg:px-8">
          <div className="md:col-span-2 space-y-3">
            <BrandLogo variant="light" />
            <p className="max-w-sm text-xs leading-relaxed text-cream-light/75">
              SmartCanteen AI — An Intelligent AI Agent-Based Canteen Management and Food Waste
              Reduction System built for modern sustainable campus life.
            </p>
          </div>
          <div className="space-y-2 text-sm">
            <p className="font-display font-bold text-amber-harvest">Student Portal</p>
            <ul className="space-y-1.5 text-xs text-cream-light/80">
              <li><Link to="/student/menu" className="hover:text-white">Explore Menu</Link></li>
              <li><Link to="/login" className="hover:text-white">Student Login</Link></li>
              <li><Link to="/register" className="hover:text-white">Create Account</Link></li>
              <li><Link to="/forgot-password" className="hover:text-white">Forgot Password</Link></li>
            </ul>
          </div>
          <div className="space-y-2 text-sm">
            <p className="font-display font-bold text-amber-harvest">Operations</p>
            <ul className="space-y-1.5 text-xs text-cream-light/80">
              <li><Link to="/admin/login" className="hover:text-white">Administrator Login</Link></li>
              <li><Link to="/design-system" className="hover:text-white">Design System Hub</Link></li>
            </ul>
          </div>
        </div>
        <div className="border-t border-white/10 py-4 text-center text-[11px] text-sage-light">
          © {new Date().getFullYear()} SmartCanteen AI · Fresh Intelligence
        </div>
      </footer>
    </div>
  );
}
