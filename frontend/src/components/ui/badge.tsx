import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold tracking-tight transition-colors whitespace-nowrap",
  {
    variants: {
      variant: {
        default: "bg-forest text-cream-light",
        sage: "bg-sage-tint text-forest",
        amber: "bg-amber-tint text-forest-deep border border-amber-harvest/40",
        cream: "bg-cream-deep text-charcoal",
        outline: "border border-forest/20 text-forest bg-white",
        danger: "bg-danger-tint text-danger border border-danger/20",
        success: "bg-emerald-50 text-emerald-800 border border-emerald-200",
        "ai-live": "bg-sage/20 text-sage-light border border-sage/40",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps extends React.HTMLAttributes<HTMLDivElement>, VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
