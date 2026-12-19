import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function MetaChip({
  children,
  variant = "default",
  className,
  title,
}: {
  children: ReactNode;
  variant?: "default" | "accent" | "muted";
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex max-w-full truncate rounded-md px-2 py-0.5 text-[11px] font-medium leading-tight ring-1",
        variant === "accent" &&
          "bg-primary/15 text-primary ring-primary/25",
        variant === "muted" &&
          "bg-zinc-800/80 text-muted ring-border",
        variant === "default" &&
          "bg-zinc-800/90 text-zinc-200 ring-border",
        className
      )}
    >
      {children}
    </span>
  );
}
