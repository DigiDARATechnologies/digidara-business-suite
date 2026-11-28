import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "whitespace-nowrap inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-tight transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-primary/20",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-primary text-primary-foreground shadow-xs",
        secondary:
          "border-transparent bg-surface-secondary text-text-primary",
        destructive:
          "border-status-danger/25 bg-status-danger-subtle text-status-danger-fg",
        outline:
          "border-border text-text-secondary bg-surface-card",
        success:
          "border-status-success/25 bg-status-success-subtle text-status-success-fg",
        warning:
          "border-status-warning/25 bg-status-warning-subtle text-status-warning-fg",
        info:
          "border-status-info/25 bg-status-info-subtle text-status-info-fg",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
  VariantProps<typeof badgeVariants> { }

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge, badgeVariants }
