import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function KeyValueList({
  items,
  className,
}: {
  items: { label: string; value: ReactNode }[];
  className?: string;
}) {
  const filtered = items.filter(
    (i) => i.value !== null && i.value !== undefined && i.value !== ""
  );
  if (!filtered.length) return null;
  return (
    <dl className={cn("divide-y divide-border rounded-xl ring-1 ring-border", className)}>
      {filtered.map(({ label, value }) => (
        <div
          key={label}
          className="grid gap-1 px-4 py-3 sm:grid-cols-[minmax(7rem,34%)_1fr] sm:gap-4 sm:py-2.5"
        >
          <dt className="text-xs font-medium text-muted">{label}</dt>
          <dd className="text-sm text-foreground break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function SectionTitle({ children }: { children: ReactNode }) {
  return (
    <h3 className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wider text-muted first:mt-0">
      {children}
    </h3>
  );
}
