import type { SeatAlertRecord } from "@/types/job";
import { cn } from "@/lib/utils";

function formatPrice(price: string): string {
  if (!price) return "";
  return price.startsWith("₹") ? price : `₹${price}`;
}

export function SeatSectionSummaryCard({
  name,
  price,
  availableCount,
  newSeats,
}: {
  name: string;
  price: string;
  availableCount: number;
  newSeats: SeatAlertRecord[];
}) {
  return (
    <article className="rounded-xl ring-1 ring-border bg-zinc-900/40 px-4 py-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h4 className="truncate text-sm font-semibold text-foreground">{name}</h4>
          {price ? (
            <p className="text-xs text-muted">{formatPrice(price)} each</p>
          ) : null}
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2.5 py-0.5 text-sm font-bold tabular-nums",
            availableCount > 0
              ? "bg-emerald-500/15 text-emerald-400"
              : "bg-zinc-800 text-muted"
          )}
        >
          {availableCount}
        </span>
      </div>

      {newSeats.length > 0 ? (
        <ul className="mt-3 space-y-1.5 border-t border-border pt-3">
          {newSeats.map((s) => (
            <li
              key={s.seat_key}
              className="flex items-center justify-between gap-2 text-xs"
            >
              <span className="font-medium text-emerald-300">
                New: Row {s.row} · Seat {s.seat}
              </span>
              <a
                className="shrink-0 font-semibold text-primary hover:underline"
                href={s.booking_url}
                target="_blank"
                rel="noreferrer"
              >
                Book
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-[11px] text-muted">No new seats on last check</p>
      )}
    </article>
  );
}
