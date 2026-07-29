"use client";

import * as TabsPrimitive from "@radix-ui/react-tabs";
import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * Tabs are underlined, not filled. A filled active tab would be a block of
 * colour, which the palette rule forbids — and an underline reads as a lit
 * segment, which is the same visual language as the filament.
 */

export const Tabs = TabsPrimitive.Root;

export const TabsList = React.forwardRef<
  React.ComponentRef<typeof TabsPrimitive.List>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.List>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.List
    ref={ref}
    className={cn(
      "flex items-stretch gap-1 border-b border-[var(--line)] overflow-x-auto",
      "[scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
      className,
    )}
    {...props}
  />
));
TabsList.displayName = "TabsList";

export const TabsTrigger = React.forwardRef<
  React.ComponentRef<typeof TabsPrimitive.Trigger>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger> & { count?: number }
>(({ className, children, count, ...props }, ref) => (
  <TabsPrimitive.Trigger
    ref={ref}
    className={cn(
      "relative whitespace-nowrap px-3 py-2.5 text-[13px] font-medium",
      "text-[var(--text-muted)] transition-colors duration-[var(--t-hover)] ease-[var(--ease)]",
      "hover:text-[var(--text)]",
      "data-[state=active]:text-[var(--text)]",
      // 2px lit rail under the active tab
      "after:absolute after:inset-x-2 after:-bottom-px after:h-[2px] after:rounded-full",
      "after:bg-[var(--supervisor)] after:opacity-0 after:transition-opacity",
      "after:duration-[var(--t-state)] data-[state=active]:after:opacity-100",
      className,
    )}
    {...props}
  >
    {children}
    {typeof count === "number" && (
      <span className="ml-1.5 tabular text-[11px] text-[var(--text-faint-aa)]">{count}</span>
    )}
  </TabsPrimitive.Trigger>
));
TabsTrigger.displayName = "TabsTrigger";

export const TabsContent = React.forwardRef<
  React.ComponentRef<typeof TabsPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Content>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.Content ref={ref} className={cn("pt-4 outline-none", className)} {...props} />
));
TabsContent.displayName = "TabsContent";
