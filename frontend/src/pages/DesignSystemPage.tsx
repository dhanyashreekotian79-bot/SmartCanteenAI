import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bell,
  Bot,
  CheckCircle2,
  Database,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
  UtensilsCrossed,
} from "lucide-react";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { NotificationPanel } from "@/components/shared/NotificationPanel";
import { EmptyState, ErrorState, FoodCardSkeleton } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { api } from "@/services/api";

const PALETTE = [
  { name: "Deep Forest Green", hex: "#173D30", role: "Primary brand & Admin chrome", text: "text-white" },
  { name: "Sage Green", hex: "#6E9D72", role: "Secondary freshness & trends", text: "text-white" },
  { name: "Warm Cream", hex: "#F5F1E7", role: "Student editorial canvas", text: "text-forest" },
  { name: "Harvest Amber", hex: "#E9A45B", role: "Accents, alerts & AI highlights", text: "text-forest-deep" },
  { name: "Soft White", hex: "#FFFFFF", role: "Operational cards & forms", text: "text-forest" },
  { name: "Charcoal", hex: "#26332C", role: "High-legibility typography", text: "text-white" },
];

export function DesignSystemPage() {
  const { toast } = useToast();
  const [confirmOpen, setConfirmOpen] = useState(false);

  const healthQuery = useQuery({
    queryKey: ["backend-health"],
    queryFn: api.health,
    retry: false,
  });

  return (
    <div className="min-h-screen bg-cream editorial-grain text-charcoal">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-cream-border bg-cream/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <BrandLogo />
          <div className="flex items-center gap-2">
            {healthQuery.isSuccess ? (
              <Badge variant="success">
                <Database className="h-3 w-3" />
                API Connected
              </Badge>
            ) : (
              <Badge variant="amber">
                <Database className="h-3 w-3" />
                API Offline
              </Badge>
            )}
            <Button asChild size="sm" variant="outline" className="rounded-full">
              <Link to="/login">Sign In</Link>
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-12 px-4 py-10 sm:px-6 lg:px-8">
        {/* Hero */}
        <motion.section
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="relative overflow-hidden rounded-3xl bg-forest p-8 text-cream-light shadow-card sm:p-12"
        >
          <div className="relative z-10 max-w-3xl space-y-5">
            <Badge variant="ai-live">
              <Sparkles className="h-3.5 w-3.5 text-amber-harvest" />
              Phase 3 · Design System Foundation
            </Badge>
            <h1 className="font-display text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl">
              Fresh Intelligence
              <span className="block text-amber-harvest">for Sustainable Campus Dining.</span>
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-cream-light/80 sm:text-lg">
              A distinctive dual-portal visual identity connecting editorial food warmth for students,
              executive clarity for administrators, and a dedicated command aesthetic for the SmartCanteen
              Intelligent Manager.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Button asChild size="lg" variant="accent" className="rounded-full">
                <Link to="/student">
                  <UtensilsCrossed className="h-4 w-4" />
                  Student Portal
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button asChild size="lg" variant="ai-outline" className="rounded-full">
                <Link to="/admin">
                  <LayoutDashboard className="h-4 w-4" />
                  Admin Portal
                </Link>
              </Button>
              <Button asChild size="lg" variant="ai-outline" className="rounded-full">
                <Link to="/admin/ai-control">
                  <Bot className="h-4 w-4" />
                  AI Control Center
                </Link>
              </Button>
            </div>
          </div>
          <div className="pointer-events-none absolute -right-16 -top-16 h-72 w-72 rounded-full bg-sage/20 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-20 right-24 h-64 w-64 rounded-full bg-amber-harvest/15 blur-3xl" />
        </motion.section>

        {/* Color Palette */}
        <section className="space-y-4">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-forest">Color Palette</h2>
            <p className="text-sm text-charcoal-muted">
              Earth-grounded greens paired with warm linen cream and restrained harvest amber signals.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {PALETTE.map((swatch) => (
              <div
                key={swatch.hex}
                className="overflow-hidden rounded-2xl border border-cream-border bg-white shadow-panel"
              >
                <div
                  className={`flex h-24 items-end justify-between p-4 ${swatch.text}`}
                  style={{ backgroundColor: swatch.hex }}
                >
                  <span className="font-display text-sm font-bold">{swatch.name}</span>
                  <code className="text-xs font-semibold opacity-90">{swatch.hex}</code>
                </div>
                <div className="px-4 py-3 text-xs font-medium text-charcoal-muted">{swatch.role}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Typography & Interactive Primitives */}
        <section className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Typography Scale</CardTitle>
              <CardDescription>Manrope (Display), DM Sans (Body), tabular numerals for KPIs.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="border-b border-cream-border pb-3">
                <p className="font-display text-3xl font-extrabold text-forest">Today&apos;s Fresh Kitchen</p>
                <span className="text-xs text-charcoal-subtle">Display H1 · Manrope ExtraBold</span>
              </div>
              <div className="border-b border-cream-border pb-3">
                <p className="font-display text-xl font-bold text-forest tabular-nums">
                  ₹14,280.50 · 142 Orders · 94.2% Accuracy
                </p>
                <span className="text-xs text-charcoal-subtle">Analytical Numeric · Tabular Nums</span>
              </div>
              <p className="text-sm leading-relaxed text-charcoal-muted">
                Every student dish card, kitchen batch schedule, and AI recommendation uses generous line
                height and clear contrast so critical canteen decisions read effortlessly on desktop, tablet,
                and mobile screens.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Buttons, Badges &amp; Dialogs</CardTitle>
              <CardDescription>Accessible shadcn/ui primitives styled for Fresh Intelligence.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="flex flex-wrap gap-2.5">
                <Button>Primary</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="accent">Accent</Button>
                <Button variant="outline">Outline</Button>
                <Button variant="soft">Soft</Button>
                <Button variant="destructive">Danger</Button>
              </div>
              <div className="flex flex-wrap gap-2">
                <StatusBadge status="COMPLETED" />
                <StatusBadge status="PREPARING" />
                <StatusBadge status="LOW_STOCK" />
                <StatusBadge status="PENDING_APPROVAL" />
                <StatusBadge status="CRITICAL" />
              </div>
              <div className="flex flex-wrap gap-2.5">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    toast({
                      title: "Prep batch saved",
                      description: "Toast notifications support success, warning, info, and error states.",
                      variant: "success",
                    })
                  }
                >
                  <Bell className="h-3.5 w-3.5" />
                  Trigger Toast
                </Button>

                <Dialog>
                  <DialogTrigger asChild>
                    <Button size="sm" variant="outline">
                      Open Modal
                    </Button>
                  </DialogTrigger>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>Fresh Intelligence Modal</DialogTitle>
                      <DialogDescription>
                        Used for recipe editing, order inspection, and AI proposal details.
                      </DialogDescription>
                    </DialogHeader>
                    <div className="space-y-3 py-2">
                      <div className="space-y-1.5">
                        <Label htmlFor="demo-dish">Sample Item Name</Label>
                        <Input id="demo-dish" placeholder="e.g., Harvest Millet Buddha Bowl" />
                      </div>
                      <div className="space-y-1.5">
                        <Label>Dietary Category</Label>
                        <Select defaultValue="VEG">
                          <SelectTrigger>
                            <SelectValue placeholder="Choose dietary tag" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="VEG">Vegetarian</SelectItem>
                            <SelectItem value="VEGAN">Vegan</SelectItem>
                            <SelectItem value="EGG">Contains Egg</SelectItem>
                            <SelectItem value="NON_VEG">Non-Vegetarian</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                    <DialogFooter>
                      <Button variant="default">
                        <CheckCircle2 className="h-4 w-4" />
                        Save Preview
                      </Button>
                    </DialogFooter>
                  </DialogContent>
                </Dialog>

                <Button size="sm" variant="outline" onClick={() => setConfirmOpen(true)}>
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Confirm Dialog
                </Button>
              </div>
            </CardContent>
          </Card>
        </section>

        {/* System States Showcase */}
        <section className="space-y-4">
          <h2 className="font-display text-2xl font-extrabold text-forest">UI States &amp; Notifications</h2>
          <Tabs defaultValue="notifications">
            <TabsList>
              <TabsTrigger value="notifications">Notifications</TabsTrigger>
              <TabsTrigger value="loading">Loading Skeleton</TabsTrigger>
              <TabsTrigger value="empty">Empty State</TabsTrigger>
              <TabsTrigger value="error">Error State</TabsTrigger>
            </TabsList>
            <TabsContent value="notifications">
              <div className="max-w-xl">
                <NotificationPanel
                  items={[
                    {
                      id: 1,
                      title: "Order #SC-0042 ready for pickup",
                      message: "Head to Counter B within your 12:45–13:15 slot.",
                      severity: "SUCCESS",
                      timeLabel: "2m ago",
                      isRead: false,
                    },
                    {
                      id: 2,
                      title: "Low stock: Fresh Paneer below threshold",
                      message: "Design preview alert showing Harvest Amber warning hierarchy.",
                      severity: "WARNING",
                      timeLabel: "18m ago",
                      isRead: false,
                    },
                    {
                      id: 3,
                      title: "Phase 2 API Connected",
                      message: "Live database health check is wired on this showcase header.",
                      severity: "INFO",
                      timeLabel: "1h ago",
                      isRead: true,
                    },
                  ]}
                  onMarkAllRead={() =>
                    toast({ title: "Marked all read", description: "Interactive preview action.", variant: "info" })
                  }
                />
              </div>
            </TabsContent>
            <TabsContent value="loading">
              <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                <FoodCardSkeleton />
                <FoodCardSkeleton />
                <FoodCardSkeleton />
              </div>
            </TabsContent>
            <TabsContent value="empty">
              <EmptyState
                title="No matching dishes found"
                description="Try clearing your search filter or exploring another meal window."
                actionLabel="Reset filters"
                onAction={() => toast({ title: "Filters reset", variant: "info" })}
              />
            </TabsContent>
            <TabsContent value="error">
              <ErrorState
                message="Could not reach the backend server. Ensure FastAPI is running and try again."
                onRetry={() => void healthQuery.refetch()}
              />
            </TabsContent>
          </Tabs>
        </section>
      </main>

      <ConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Approve Consequential Action?"
        description="SmartCanteen Intelligent Manager requires explicit administrator authorization before committing stock or preparation changes."
        confirmLabel="Confirm Action"
        onConfirm={() => {
          setConfirmOpen(false);
          toast({ title: "Confirmed (UI preview)", variant: "success" });
        }}
      />
    </div>
  );
}
