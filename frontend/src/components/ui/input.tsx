// src/components/ui/input.tsx
import * as React from "react";
import { cn } from "@/lib/utils";

// Reusable styled <input> component
// - Uses forwardRef so it works with React Hook Form and other ref consumers
// - Applies consistent Tailwind classes for styling and states
export const Input = React.forwardRef<
  HTMLInputElement,
  React.ComponentProps<"input">
>(
  (
    { className, type = "text", ...props }, // default type = "text"
    ref
  ) => {
    return (
      <input
        ref={ref} // forward the ref to the native input
        type={type}
        data-slot="input"
        className={cn(
          // === Base styles ===
          "flex h-9 w-full min-w-0 rounded-md border bg-transparent px-3 py-1 text-base shadow-xs transition-[color,box-shadow] outline-none md:text-sm",
          "file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium",
          "file:text-foreground placeholder:text-muted-foreground selection:bg-primary selection:text-primary-foreground",
          "dark:bg-input/30 border-input",
          // === Focus styles ===
          "focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-[3px]",
          // === Validation / error styles ===
          "aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 aria-invalid:border-destructive",
          // === Disabled state ===
          "disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50",
          className
        )}
        {...props}
      />
    );
  }
);

Input.displayName = "Input";
