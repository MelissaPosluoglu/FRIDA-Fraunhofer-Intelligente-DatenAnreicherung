import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  // 1) clsx flattens/filters inputs into a space-separated string
  // 2) twMerge cleans up conflicting Tailwind utilities
  return twMerge(clsx(inputs))
}
