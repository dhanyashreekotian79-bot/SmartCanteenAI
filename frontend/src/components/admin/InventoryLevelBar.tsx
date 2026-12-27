import { StatusBadge } from "@/components/shared/StatusBadges";
import { cn } from "@/lib/utils";

export function InventoryLevelBar({
  name,
  current,
  reorder,
  max,
  unit,
  expiryLabel,
}: {
  name: string;
  current: number;
  reorder: number;
  max: number;
  unit: string;
  expiryLabel?: string;
}) {
  const pct = Math.min(100, Math.max(2, Math.round((current / Math.max(max, 1)) * 100)));
  const reorderPct = Math.min(95, Math.max(5, Math.round((reorder / Math.max(max, 1)) * 100)));
  const isCritical = current <= reorder * 0.6;
  const isLow = !isCritical && current <= reorder;

  const status = isCritical ? "CRITICAL" : isLow ? "LOW_STOCK" : "OK";
  const barColor = isCritical ? "bg-danger" : isLow ? "bg-amber-harvest" : "bg-sage";

  return (
    <div className="space-y-2 rounded-xl border border-surface-border bg-white p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-display text-sm font-bold text-forest">{name}</p>
          {expiryLabel && <p className="text-[11px] text-charcoal-subtle">{expiryLabel}</p>}
        </div>
        <div className="flex items-center gap-2.5">
          <span className="text-xs font-semibold text-charcoal tabular-nums">
            {current} / {max} {unit}
          </span>
          <StatusBadge status={status} />
        </div>
      </div>

      <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-cream-deep/80">
        <div
          className={cn("h-full rounded-full transition-all duration-500", barColor)}
          style={{ width: `${pct}%` }}
        />
        <span
          className="absolute bottom-0 top-0 w-0.5 bg-forest/60"
          style={{ left: `${reorderPct}%` }}
          title={`Reorder threshold: ${reorder} ${unit}`}
        />
      </div>
    </div>
  );
}
