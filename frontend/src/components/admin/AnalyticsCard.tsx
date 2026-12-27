import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface AnalyticsCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  trend?: {
    label: string;
    positive?: boolean;
  };
  icon: LucideIcon;
  tone?: "forest" | "sage" | "amber" | "danger";
  className?: string;
}

export function AnalyticsCard({
  title,
  value,
  subtitle,
  trend,
  icon: Icon,
  tone = "forest",
  className,
}: AnalyticsCardProps) {
  const iconStyles: Record<NonNullable<AnalyticsCardProps["tone"]>, string> = {
    forest: "bg-forest/10 text-forest",
    sage: "bg-sage-tint text-sage-dark",
    amber: "bg-amber-tint text-amber-deep",
    danger: "bg-danger-tint text-danger",
  };

  return (
    <div
      className={cn(
        "rounded-2xl border border-surface-border bg-white p-5 shadow-panel transition-all duration-200 hover:shadow-soft",
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-charcoal-subtle">{title}</p>
          <p className="mt-2 font-display text-3xl font-extrabold tracking-tight text-forest tabular-nums">
            {value}
          </p>
        </div>
        <div className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-xl", iconStyles[tone])}>
          <Icon className="h-5 w-5" />
        </div>
      </div>

      {(subtitle || trend) && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          {trend ? (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 font-semibold tabular-nums",
                trend.positive ? "bg-sage-tint text-sage-dark" : "bg-amber-tint text-amber-deep"
              )}
            >
              {trend.positive ? (
                <ArrowUpRight className="h-3.5 w-3.5" />
              ) : (
                <ArrowDownRight className="h-3.5 w-3.5" />
              )}
              {trend.label}
            </span>
          ) : (
            <span />
          )}
          {subtitle && <span className="text-charcoal-muted">{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
