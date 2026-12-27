import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-semibold transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 active:scale-[0.98]",
  {
    variants: {
      variant: {
        default: "bg-forest text-cream-light hover:bg-forest-mid shadow-soft",
        secondary: "bg-sage text-white hover:bg-sage-dark shadow-soft",
        accent: "bg-amber-harvest text-forest-deep hover:bg-amber-deep shadow-soft",
        outline: "border border-forest/20 bg-white text-forest hover:bg-cream hover:border-forest/40",
        ghost: "text-charcoal hover:bg-forest/5 hover:text-forest",
        soft: "bg-sage-tint text-forest hover:bg-sage/25",
        destructive: "bg-danger text-white hover:bg-danger/90 shadow-soft",
        "ai-outline": "border border-sage/40 bg-forest-deep/50 text-cream-light hover:bg-sage/20",
      },
      size: {
        default: "h-10 px-4 py-2",
        sm: "h-8 rounded-md px-3 text-xs",
        lg: "h-12 rounded-xl px-6 text-base",
        icon: "h-10 w-10",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />;
  }
);
Button.displayName = "Button";

export { Button, buttonVariants };
