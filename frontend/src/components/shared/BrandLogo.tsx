import { Leaf } from "lucide-react";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  variant?: "dark" | "light";
  compact?: boolean;
  className?: string;
}

export function BrandLogo({ variant = "dark", compact = false, className }: BrandLogoProps) {
  const isLight = variant === "light";
  return (
    <div className={cn("flex items-center gap-2.5 select-none", className)}>
      <div
        className={cn(
          "relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl shadow-soft",
          isLight ? "bg-sage/20 text-amber-harvest border border-sage/35" : "bg-forest text-amber-harvest"
        )}
      >
        <Leaf className="h-5 w-5" strokeWidth={2.2} />
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-sage" />
      </div>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span
            className={cn(
              "font-display text-base font-extrabold tracking-tight",
              isLight ? "text-cream-light" : "text-forest"
            )}
          >
            SmartCanteen<span className={isLight ? "text-amber-harvest" : "text-sage-dark"}> AI</span>
          </span>
          <span
            className={cn(
              "mt-0.5 text-[10px] font-semibold uppercase tracking-[0.14em]",
              isLight ? "text-sage-light" : "text-charcoal-subtle"
            )}
          >
            Fresh Intelligence
          </span>
        </div>
      )}
    </div>
  );
}
