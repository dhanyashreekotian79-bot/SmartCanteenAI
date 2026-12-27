import { Badge } from "@/components/ui/badge";
import type { DietaryType } from "@/types/api";

export function DietaryBadge({ type }: { type: DietaryType }) {
  const map: Record<DietaryType, { label: string; dot: string; variant: "sage" | "amber" | "danger" }> = {
    VEG: { label: "Veg", dot: "bg-sage-dark", variant: "sage" },
    VEGAN: { label: "Vegan", dot: "bg-emerald-600", variant: "sage" },
    EGG: { label: "Egg", dot: "bg-amber-deep", variant: "amber" },
    NON_VEG: { label: "Non-Veg", dot: "bg-danger", variant: "danger" },
  };
  const cfg = map[type] ?? map.VEG;
  return (
    <Badge variant={cfg.variant} className="font-semibold">
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </Badge>
  );
}

export function StatusBadge({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  const normalized = status.toUpperCase();
  const variantMap: Record<string, "sage" | "amber" | "danger" | "success" | "cream" | "default" | "ai-live"> = {
    OK: "success",
    ACTIVE: "success",
    COMPLETED: "success",
    READY: "sage",
    VERIFIED: "success",
    APPROVED: "success",
    EXECUTED: "success",
    HEALTHY: "ai-live",
    CONFIRMED: "sage",
    PREPARING: "amber",
    PENDING: "amber",
    PENDING_APPROVAL: "amber",
    LOW: "amber",
    LOW_STOCK: "amber",
    EXPIRING_SOON: "amber",
    CRITICAL: "danger",
    CANCELLED: "danger",
    REJECTED: "danger",
    FAILED: "danger",
    UNAVAILABLE: "cream",
  };
  const label = normalized.replace(/_/g, " ");
  return (
    <Badge variant={variantMap[normalized] ?? "cream"} className={className}>
      {label}
    </Badge>
  );
}
