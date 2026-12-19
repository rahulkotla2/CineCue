import { useState } from "react";
import type { SectionAvailability } from "@/lib/seatMonitor";
import { cn } from "@/lib/utils";

export function SectionAvailabilityList({
  sections,
  className,
  dense,
}: {
  sections: SectionAvailability[];
  className?: string;
  dense?: boolean;
}) {
  if (!sections.length) {
    return <span className="text-muted">—</span>;
  }
  return (
    <ul className={cn(dense ? "space-y-1" : "space-y-1.5", className)}>
      {sections.map((s) => (
        <li
          key={s.monitor_key}
          className={cn(
            "flex items-center justify-between gap-3",
            dense ? "text-xs" : "text-sm"
          )}
        >
          <span className="min-w-0 truncate font-medium text-foreground">{s.name}</span>
          <span className="shrink-0 tabular-nums text-muted">
            {s.availableCount}
            {s.price ? (
              <span className="ml-2 text-[10px] text-muted-foreground">
                ₹{String(s.price).replace(/^₹/, "")}
              </span>
            ) : null}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Compact summary with optional expand for many sections. */
export function SectionAvailabilitySummary({
  sections,
  totalAvailable,
  maxInline = 2,
  className,
}: {
  sections: SectionAvailability[];
  totalAvailable: number;
  maxInline?: number;
  className?: string;
}) {
  const [open, setOpen] = useState(false);

  if (!sections.length) {
    return (
      <span className={cn("text-sm font-semibold text-foreground", className)}>
        {totalAvailable > 0 ? String(totalAvailable) : "—"}
      </span>
    );
  }

  const inline = sections.slice(0, maxInline);
  const overflow = sections.slice(maxInline);
  const inlineText = inline.map((s) => `${s.name}: ${s.availableCount}`).join(", ");

  return (
    <div className={cn("relative min-w-0", className)}>
      <p className="text-sm font-semibold tabular-nums text-foreground">
        {totalAvailable} seat{totalAvailable === 1 ? "" : "s"}
      </p>
      <div className="mt-0.5 flex flex-wrap items-center gap-x-1 gap-y-0.5 text-[11px] leading-snug text-muted">
        <span className="min-w-0 truncate">{inlineText}</span>
        {overflow.length > 0 ? (
          <button
            type="button"
            className="shrink-0 font-semibold text-primary hover:underline"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
          >
            +{overflow.length} section{overflow.length === 1 ? "" : "s"}
          </button>
        ) : null}
      </div>
      {open && overflow.length > 0 ? (
        <div
          className="absolute left-0 top-full z-30 mt-2 w-[min(100%,16rem)] rounded-xl bg-zinc-900 p-3 shadow-xl ring-1 ring-border"
          role="dialog"
          aria-label="All sections"
        >
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
            All monitored sections
          </p>
          <SectionAvailabilityList sections={sections} dense />
          <button
            type="button"
            className="mt-2 text-xs font-medium text-primary hover:underline"
            onClick={() => setOpen(false)}
          >
            Close
          </button>
        </div>
      ) : null}
    </div>
  );
}

export function MonitoredSectionsField({
  sections,
  maxNames = 3,
}: {
  sections: SectionAvailability[] | SeatSectionLite[];
  maxNames?: number;
}) {
  const [open, setOpen] = useState(false);
  const names = sections.map((s) => ("name" in s ? s.name : String(s)));
  if (!names.length) return <span>—</span>;
  const shown = names.slice(0, maxNames).join(", ");
  const rest = names.length - maxNames;
  return (
    <span className="inline">
      {shown}
      {rest > 0 ? (
        <>
          {", "}
          <button
            type="button"
            className="font-semibold text-primary hover:underline"
            onClick={() => setOpen((v) => !v)}
          >
            +{rest} more
          </button>
          {open ? (
            <span className="mt-1 block text-xs text-muted">{names.join(", ")}</span>
          ) : null}
        </>
      ) : null}
    </span>
  );
}

type SeatSectionLite = { name: string };
