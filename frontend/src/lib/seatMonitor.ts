import type {
  Job,
  LastResult,
  LayoutSeat,
  SeatAlertRecord,
  SeatCheckResultPayload,
  SeatSection,
} from "@/types/job";
import { isSeatLayoutJob } from "@/lib/trackerKind";

export interface SectionAvailability {
  monitor_key: string;
  name: string;
  price: string;
  availableCount: number;
}

export interface SeatMonitorSnapshot {
  isSeatTracker: boolean;
  lastPoll: SeatCheckResultPayload | null;
  lastFetchedAt: string | null;
  baselineEstablished: boolean;
  addedSeats: SeatAlertRecord[];
  availableBySection: SectionAvailability[];
  totalAvailable: number;
  showDateCode: string | null;
  fetchFailed: boolean;
  fetchError: string | null;
  monitoredSectionCount: number;
  showContext: Record<string, string>;
  hasPollData: boolean;
  layoutSeats: LayoutSeat[];
  layoutAreaOrder: string[];
}

function isSeatPollResult(r: unknown): r is SeatCheckResultPayload {
  return (
    typeof r === "object" &&
    r !== null &&
    "available_count" in r &&
    !("date_code" in r)
  );
}

export function pickLastSeatPoll(job: Job): SeatCheckResultPayload | null {
  const lr = job.last_result;
  if (!lr || lr.phase !== "monitor" || !lr.results?.length) return null;
  for (let i = lr.results.length - 1; i >= 0; i--) {
    const r = lr.results[i];
    if (isSeatPollResult(r) && !r.fetch_failed) return r;
  }
  const last = lr.results[lr.results.length - 1];
  return isSeatPollResult(last) ? last : null;
}

export function sectionCatalog(job: Job): SeatSection[] {
  if (job.discovered_sections?.length) return job.discovered_sections;
  const fromConfig = job.config.section_catalog;
  return Array.isArray(fromConfig) ? (fromConfig as SeatSection[]) : [];
}

export function monitoredSectionKeys(job: Job): string[] {
  const keys = job.config.section_monitor_keys;
  return Array.isArray(keys) ? keys.map(String) : [];
}

function showContextFromJob(job: Job): Record<string, string> {
  const fromConfig = job.config.show_context;
  if (fromConfig && typeof fromConfig === "object") {
    return fromConfig as Record<string, string>;
  }
  const lr = job.last_result;
  if (lr?.phase === "discovery" && lr.show_context) return lr.show_context;
  if (job.discovery?.show_context) return job.discovery.show_context;
  return {};
}

export function extractSeatMonitor(job: Job): SeatMonitorSnapshot {
  const isSeatTracker = isSeatLayoutJob(job);
  const dates = job.config.dates as string[] | undefined;
  const showDateCode = dates?.[0] ?? null;
  const showContext = showContextFromJob(job);
  const monitorKeys = new Set(monitoredSectionKeys(job));
  const catalog = sectionCatalog(job);

  const empty: SeatMonitorSnapshot = {
    isSeatTracker,
    lastPoll: null,
    lastFetchedAt: null,
    baselineEstablished: false,
    addedSeats: [],
    availableBySection: [],
    totalAvailable: 0,
    showDateCode,
    fetchFailed: false,
    fetchError: null,
    monitoredSectionCount: monitorKeys.size || catalog.length,
    showContext,
    hasPollData: false,
    layoutSeats: [],
    layoutAreaOrder: [],
  };

  if (!isSeatTracker) return empty;

  const sectionMap = new Map<string, SectionAvailability>();
  const seedCatalog = catalog.filter(
    (s) => !monitorKeys.size || monitorKeys.has(s.monitor_key)
  );
  for (const sec of seedCatalog) {
    sectionMap.set(sec.monitor_key, {
      monitor_key: sec.monitor_key,
      name: sec.name,
      price: String(sec.price ?? sec.price_label ?? ""),
      availableCount: 0,
    });
  }

  const lastPoll = pickLastSeatPoll(job);
  if (!lastPoll) {
    empty.availableBySection = [...sectionMap.values()].sort((a, b) =>
      a.name.localeCompare(b.name)
    );
    return empty;
  }

  for (const seat of lastPoll.available_seats ?? []) {
    const key = seat.section_monitor_key || seat.section_name;
    let row = sectionMap.get(key);
    if (!row) {
      row = {
        monitor_key: key,
        name: seat.section_name || key,
        price: seat.price ?? "",
        availableCount: 0,
      };
      sectionMap.set(key, row);
    }
    row.availableCount += 1;
  }

  const availableBySection = [...sectionMap.values()].sort((a, b) =>
    a.name.localeCompare(b.name)
  );

  return {
    isSeatTracker: true,
    lastPoll,
    lastFetchedAt: lastPoll.fetched_at ?? null,
    baselineEstablished: Boolean(lastPoll.baseline_established),
    addedSeats: lastPoll.added ?? [],
    availableBySection,
    totalAvailable: lastPoll.available_count ?? 0,
    showDateCode,
    fetchFailed: Boolean(lastPoll.fetch_failed),
    fetchError: lastPoll.fetch_error,
    monitoredSectionCount: monitorKeys.size || availableBySection.length,
    showContext,
    hasPollData: true,
    layoutSeats: lastPoll.layout_seats ?? [],
    layoutAreaOrder: lastPoll.layout_area_order ?? [],
  };
}

export function formatSectionCountsInline(
  sections: SectionAvailability[],
  maxParts = 2
): { inline: string; overflow: SectionAvailability[] } {
  if (!sections.length) {
    return { inline: "—", overflow: [] };
  }
  const parts = sections.slice(0, maxParts).map((s) => `${s.name}: ${s.availableCount}`);
  const overflow = sections.slice(maxParts);
  return {
    inline: parts.join(", ") + (overflow.length ? "…" : ""),
    overflow,
  };
}

export function summarizeSeatLastResult(lr: LastResult | null): string {
  if (!lr) return "No data yet";
  if (lr.phase === "discovery") {
    const n = lr.section_count ?? lr.sections?.length ?? 0;
    return `${n} sections discovered`;
  }
  const last = lr.results?.[lr.results.length - 1];
  if (!last || !isSeatPollResult(last)) return "Monitor idle";
  if (last.fetch_failed) return "Last check failed";
  if (last.baseline_established && !last.added?.length) return "Baseline set";
  if (last.added?.length) return `${last.added.length} new seat(s) on last check`;
  return `${last.available_count ?? 0} seats available (monitored sections)`;
}
