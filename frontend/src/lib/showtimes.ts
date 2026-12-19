import type { Job, ShowRecord } from "../types/job";
import { formatDateTime, formatRelative } from "./datetime";

export interface GroupedShowtimes {
  shows: ShowRecord[];
  addedKeys: Set<string>;
  /** Known slots from last fetch (not in addedKeys). */
  baselineKeys: Set<string>;
  movies: string[];
  showDateCode: string | null;
  lastFetchedAt: string | null;
  baselineEstablished: boolean;
}

function moviesFromShows(shows: ShowRecord[], job: Job): string[] {
  if (job.discovered_movies.length > 0) return job.discovered_movies;
  return [...new Set(shows.map((s) => s.movie_title).filter(Boolean))].sort();
}

function fromDiscovery(job: Job): GroupedShowtimes | null {
  const lr = job.last_result;
  let shows: ShowRecord[] = [];
  if (lr?.phase === "discovery" && lr.shows?.length) {
    shows = lr.shows;
  } else if (job.discovery?.shows?.length) {
    shows = job.discovery.shows;
  }
  if (!shows.length) return null;
  const dates = job.config.dates as string[] | undefined;
  return {
    shows,
    addedKeys: new Set(),
    baselineKeys: new Set(shows.map((s) => s.show_key)),
    movies: moviesFromShows(shows, job),
    showDateCode: dates?.[0] ?? shows[0]?.date_code ?? null,
    lastFetchedAt: null,
    baselineEstablished: false,
  };
}

function fromMonitor(job: Job): GroupedShowtimes | null {
  const lr = job.last_result;
  if (lr?.phase !== "monitor" || !lr.results?.length) return null;

  const lastAny = lr.results[lr.results.length - 1];
  if (lastAny && "available_count" in lastAny) {
    return null;
  }

  const dates = job.config.dates as string[] | undefined;
  let picked: import("../types/job").CheckResultPayload | null = null;

  const results = lr.results as import("../types/job").CheckResultPayload[];

  for (let i = results.length - 1; i >= 0; i--) {
    const r = results[i];
    if (!r.fetch_failed && r.shows?.length) {
      picked = r;
      break;
    }
  }
  if (!picked) {
    const last = results[results.length - 1];
    if (last.shows?.length) picked = last;
  }
  if (!picked?.shows?.length) return null;

  const addedKeys = new Set((picked.added ?? []).map((s) => s.show_key));
  const baselineKeys = new Set(
    picked.shows.filter((s) => !addedKeys.has(s.show_key)).map((s) => s.show_key)
  );

  return {
    shows: picked.shows,
    addedKeys,
    baselineKeys,
    movies: moviesFromShows(picked.shows, job),
    showDateCode: picked.date_code ?? dates?.[0] ?? null,
    lastFetchedAt: picked.fetched_at ?? null,
    baselineEstablished: Boolean(
      picked.baseline_established ||
        lr.results.some((r) => r.baseline_established && !r.fetch_failed)
    ),
  };
}

export function extractShowtimes(job: Job): GroupedShowtimes {
  const monitor = fromMonitor(job);
  if (monitor) return monitor;

  const discovery = fromDiscovery(job);
  if (discovery) return discovery;

  return {
    shows: [],
    addedKeys: new Set(),
    baselineKeys: new Set(),
    movies: job.discovered_movies,
    showDateCode: (job.config.dates as string[] | undefined)?.[0] ?? null,
    lastFetchedAt: null,
    baselineEstablished: false,
  };
}

export function groupByMovie(shows: ShowRecord[]): Map<string, ShowRecord[]> {
  const map = new Map<string, ShowRecord[]>();
  for (const s of shows) {
    const title = s.movie_title || "Unknown";
    const list = map.get(title) ?? [];
    list.push(s);
    map.set(title, list);
  }
  for (const [, list] of map) {
    list.sort((a, b) => {
      const ad = a.show_date_time || a.show_time_label;
      const bd = b.show_date_time || b.show_time_label;
      return ad.localeCompare(bd);
    });
  }
  return map;
}

export function formatWhen(iso: string | null): string {
  return formatDateTime(iso);
}

export function relativeWhen(iso: string | null): string {
  return formatRelative(iso);
}

export function statusTone(status: string): "ok" | "wait" | "run" | "err" | "off" {
  switch (status) {
    case "running":
      return "run";
    case "awaiting_schedule":
      return "wait";
    case "discovering":
    case "warming":
      return "wait";
    case "error":
      return "err";
    case "stopped":
      return "off";
    default:
      return "off";
  }
}

export function pipelineStep(status: string): number {
  const order = [
    "discovering",
    "awaiting_schedule",
    "warming",
    "running",
    "stopped",
    "error",
  ];
  const idx = order.indexOf(status);
  return idx >= 0 ? idx : 0;
}

export function summarizeLastResult(
  lr: import("../types/job").LastResult | null
): string {
  if (!lr) return "No data yet";
  if (lr.phase === "discovery") {
    if (lr.tracker_type === "seat_layout" || lr.sections?.length) {
      return `${lr.section_count ?? lr.sections?.length ?? 0} sections discovered`;
    }
    return `${lr.show_count ?? lr.shows?.length ?? 0} showtimes discovered`;
  }
  const last = lr.results?.[lr.results.length - 1];
  if (!last) return "Monitor idle";
  if ("available_count" in last) {
    if (last.fetch_failed) return "Last check failed";
    if (last.baseline_established && !last.added?.length) return "Baseline set";
    if (last.added?.length) return `${last.added.length} new seat(s) on last check`;
    return `${last.available_count ?? 0} seats available (selected)`;
  }
  if (last.fetch_failed) return "Last check failed";
  if (last.shows_from_cache && (last.shows?.length ?? 0) > 0) {
    return `${last.shows?.length ?? 0} showtimes (last live fetch empty — cached)`;
  }
  if (last.baseline_established && !last.added?.length) return "Baseline set";
  if (last.added?.length) return `${last.added.length} new slot(s) on last check`;
  return `${last.shows?.length ?? 0} showtimes tracked`;
}
