import { useMemo } from "react";
import type { LayoutSeat } from "@/types/job";
import {
  buildRowGrid,
  buildSectionBlocks,
  formatRowLabel,
  formatSeatMarker,
  isMonitored,
  layoutAreaOrder,
  rowWidth,
  SEAT_GAP,
  seatRectClass,
} from "@/lib/seatMapLayout";
import { cn } from "@/lib/utils";

function hallStats(seats: LayoutSeat[]) {
  const monitored = seats.filter(isMonitored);
  let avail = 0;
  for (const s of monitored) if (s.available) avail += 1;
  return {
    avail,
    sold: monitored.length - avail,
    sections: new Set(seats.map((s) => s.area_code)).size,
  };
}

export function TheatreSeatMap({
  seats,
  areaOrder,
  highlightKeys = new Set<string>(),
  compact = false,
  className,
}: {
  seats: LayoutSeat[];
  areaOrder?: string[];
  highlightKeys?: Set<string>;
  compact?: boolean;
  className?: string;
}) {
  const { blocks, cell, maxRowW, stats } = useMemo(() => {
    const order = layoutAreaOrder(seats, areaOrder);
    const bl = buildSectionBlocks(seats, order);
    const st = hallStats(seats);
    let maxW = 40;
    for (const block of bl) {
      for (const { seats: rowSeats } of buildRowGrid(block.seats)) {
        maxW = Math.max(maxW, rowWidth(rowSeats, 10, SEAT_GAP));
      }
    }
    const cell = compact
      ? Math.max(7, Math.min(11, Math.floor(520 / Math.max(maxW / 11, 1))))
      : Math.max(8, Math.min(12, Math.floor(680 / Math.max(maxW / 11, 1))));
    return { blocks: bl, cell, maxRowW: maxW, stats: st };
  }, [seats, areaOrder, compact]);

  if (!seats.length) {
    return (
      <p className={cn("text-xs text-muted", className)}>
        No hall layout yet — run <strong className="text-foreground">Check now</strong>.
      </p>
    );
  }

  return (
    <div className={cn("min-w-0", className)}>
      <p className="mb-2 text-[11px] text-muted">
        {stats.sections} price sections (BMS order) · monitored: {stats.avail} available,{" "}
        {stats.sold} sold · top = back of hall ·{" "}
        <strong className="text-foreground">screen at bottom</strong>
      </p>
      <div
        className={cn(
          "overflow-auto rounded-lg ring-1 ring-border p-3",
          compact ? "max-h-[65vh]" : ""
        )}
      >
        <div className="mx-auto min-w-[min(100%,720px)] space-y-0">
          {blocks.map((block, bi) => (
            <div key={block.area_code}>
              {bi > 0 ? (
                <div
                  className="my-3 border-t border-zinc-700/80"
                  role="separator"
                  aria-hidden
                />
              ) : null}
              <p
                className={cn(
                  "mb-2 text-xs font-semibold",
                  block.monitored ? "text-foreground" : "text-muted"
                )}
              >
                {block.section_name}
                {block.monitored ? (
                  <span className="ml-2 font-normal text-emerald-500/90">· watching</span>
                ) : (
                  <span className="ml-2 font-normal text-muted">· not monitored</span>
                )}
              </p>
              <div className="space-y-0.5">
                {buildRowGrid(block.seats).map(({ row, seats: rowSeats }) => {
                  const rw = rowWidth(rowSeats, cell, SEAT_GAP);
                  return (
                    <div
                      key={`${block.area_code}-${row}`}
                      className="flex items-center gap-2"
                      style={{ minHeight: cell + 2 }}
                    >
                      <span
                        className="w-9 shrink-0 text-right text-sm font-bold tabular-nums text-zinc-100"
                        title={`Row ${formatRowLabel(row)}`}
                      >
                        {formatRowLabel(row)}
                      </span>
                      <div
                        className="flex flex-1 justify-center gap-0.5"
                        style={{ maxWidth: maxRowW + 8, marginLeft: "auto", marginRight: "auto" }}
                      >
                        <div className="flex gap-0.5" style={{ width: rw }}>
                          {rowSeats.map((seat) => {
                            const hi = highlightKeys.has(seat.seat_key);
                            return (
                              <div
                                key={seat.seat_key}
                                className="relative shrink-0"
                                style={{ width: cell, height: cell }}
                                title={
                                  hi
                                    ? `New: Row ${seat.row} Seat ${seat.seat}`
                                    : `Row ${seat.row} Seat ${seat.seat}`
                                }
                              >
                                <svg
                                  width={cell}
                                  height={cell}
                                  className="block overflow-visible"
                                  aria-hidden
                                >
                                  <rect
                                    width={cell}
                                    height={cell}
                                    rx={2}
                                    className={seatRectClass(seat, highlightKeys)}
                                    strokeWidth={hi ? 1.5 : 0.5}
                                  />
                                </svg>
                                {hi && cell >= 8 ? (
                                  <span
                                    className="pointer-events-none absolute inset-0 flex items-center justify-center text-[7px] font-bold leading-none text-zinc-900"
                                    style={{ fontSize: Math.max(6, cell * 0.38) }}
                                  >
                                    {seat.seat}
                                  </span>
                                ) : null}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          <div
            className="mt-4 rounded-md bg-zinc-800 py-2 text-center text-xs font-medium text-zinc-300 ring-1 ring-zinc-600"
            role="img"
            aria-label="Screen"
          >
            SCREEN — this way
          </div>
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted">
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-emerald-600" />
          Available (watching)
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-zinc-600" />
          Sold (watching)
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-slate-600" />
          Other sections
        </span>
        {highlightKeys.size > 0 ? (
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-amber-400" />
            New:{" "}
            {[...highlightKeys]
              .slice(0, 6)
              .map((key) => {
                const s = seats.find((x) => x.seat_key === key);
                return s ? formatSeatMarker(s) : key;
              })
              .join(", ")}
          </span>
        ) : null}
      </div>
    </div>
  );
}
