import type { LayoutSeat } from "@/types/job";

export interface RowGrid {
  row: string;
  seats: LayoutSeat[];
}

export interface LayoutSectionBlock {
  area_code: string;
  section_name: string;
  section_monitor_key: string;
  monitored: boolean;
  seats: LayoutSeat[];
}

export function buildRowGrid(seats: LayoutSeat[]): RowGrid[] {
  const order: string[] = [];
  const byRow = new Map<string, LayoutSeat[]>();
  for (const seat of seats) {
    const row = seat.row || "?";
    if (!byRow.has(row)) {
      order.push(row);
      byRow.set(row, []);
    }
    byRow.get(row)!.push(seat);
  }
  return order.map((row) => ({ row, seats: byRow.get(row) ?? [] }));
}

export function layoutAreaOrder(
  layoutSeats: LayoutSeat[],
  areaOrderFromPoll?: string[]
): string[] {
  if (areaOrderFromPoll?.length) {
    return areaOrderFromPoll.filter(Boolean);
  }
  const seen: string[] = [];
  for (const s of layoutSeats) {
    const ac = s.area_code;
    if (ac && !seen.includes(ac)) seen.push(ac);
  }
  return seen;
}

export function buildSectionBlocks(
  layoutSeats: LayoutSeat[],
  areaOrder: string[]
): LayoutSectionBlock[] {
  const byArea = new Map<string, LayoutSeat[]>();
  const meta = new Map<
    string,
    { name: string; monitor_key: string; monitored: boolean }
  >();
  for (const seat of layoutSeats) {
    const ac = seat.area_code;
    if (!ac) continue;
    if (!byArea.has(ac)) byArea.set(ac, []);
    byArea.get(ac)!.push(seat);
    if (!meta.has(ac)) {
      meta.set(ac, {
        name: seat.section_name || ac,
        monitor_key: seat.section_monitor_key || ac,
        monitored: seat.monitored !== false,
      });
    }
  }
  const blocks: LayoutSectionBlock[] = [];
  const seen = new Set<string>();
  for (const ac of areaOrder) {
    const seats = byArea.get(ac);
    if (!seats || seen.has(ac)) continue;
    seen.add(ac);
    const m = meta.get(ac)!;
    blocks.push({
      area_code: ac,
      section_name: m.name,
      section_monitor_key: m.monitor_key,
      monitored: m.monitored,
      seats,
    });
  }
  for (const ac of [...byArea.keys()].sort()) {
    if (seen.has(ac)) continue;
    const m = meta.get(ac)!;
    blocks.push({
      area_code: ac,
      section_name: m.name,
      section_monitor_key: m.monitor_key,
      monitored: m.monitored,
      seats: byArea.get(ac)!,
    });
  }
  return blocks;
}

export function rowWidth(rowSeats: LayoutSeat[], cell: number, gap: number): number {
  if (!rowSeats.length) return 0;
  return rowSeats.length * (cell + gap) - gap;
}

export function isMonitored(seat: LayoutSeat): boolean {
  return seat.monitored !== false;
}

export function seatRectClass(seat: LayoutSeat, highlightKeys: Set<string>): string {
  if (highlightKeys.has(seat.seat_key)) {
    return "fill-amber-400 stroke-amber-200";
  }
  if (!isMonitored(seat)) {
    return seat.available
      ? "fill-slate-600/90 stroke-slate-500/60"
      : "fill-zinc-800/90 stroke-zinc-700/50";
  }
  return seat.available
    ? "fill-emerald-600 stroke-emerald-500/80"
    : "fill-zinc-600 stroke-zinc-500";
}

export const ROW_LABEL_W = 44;
export const SEAT_GAP = 2;
export const BLOCK_GAP = 12;

/** Label shown beside each row (letter or number from BMS). */
export function formatRowLabel(row: string): string {
  return row.trim() || "?";
}

/** Short label on highlighted seats: row + seat number. */
export function formatSeatMarker(seat: LayoutSeat): string {
  const r = formatRowLabel(seat.row);
  const s = String(seat.seat ?? "").trim();
  if (r && s) return `${r}·${s}`;
  return s || r;
}
