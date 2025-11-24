"use client"

import * as React from "react"
import * as LabelPrimitive from "@radix-ui/react-label"

import { cn } from "@/lib/utils"

// Accessible <label> component built on top of Radix Label
// - Uses Radix for correct semantics and accessibility
// - Styled with Tailwind classes for spacing, typography, and disabled states
function Label({
  className,
  ...props
}: React.ComponentProps<typeof LabelPrimitive.Root>) {
  return (
    <LabelPrimitive.Root
      data-slot="label"
      className={cn(
        // === Base styles ===
        "flex items-center gap-2 text-sm leading-none font-medium select-none",
        // === Disabled states (when parent group or peer input is disabled) ===
        "group-data-[disabled=true]:pointer-events-none group-data-[disabled=true]:opacity-50",
        "peer-disabled:cursor-not-allowed peer-disabled:opacity-50",
        className
      )}
      {...props}
    />
  )
}

export { Label }
