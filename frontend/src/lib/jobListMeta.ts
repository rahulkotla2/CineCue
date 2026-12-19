import type { Job, ShowRecord } from "@/types/job";
import { formatBmsDateCodeShort } from "@/lib/datetime";
import { extractSeatMonitor } from "@/lib/seatMonitor";
import { extractShowtimes } from "@/lib/showtimes";
import { isSeatLayoutJob } from "@/lib/trackerKind";

export interface JobListDisplay {
  theatreKey: string;
  theatreName: string;
  dateCode: string | null;
  dateLabel: string;
  languageLabel: string;
  /** Primary language for grouping (e.g. Telugu). */
  languageKey: string;
  languageGroupLabel: string;
  timeLabel: string;
  /** Minutes from midnight for sorting (9999 if unknown). */
  sortMinutes: number;
  title: string;
  kindLabel: string;
}

const LANGUAGE_ORDER = [
  "telugu",
  "hindi",
  "english",
  "tamil",
  "kannada",
  "malayalam",
  "marathi",
  "bengali",
  "punjabi",
];

function showContext(job: Job): Record<string, string> {
  return extractSeatMonitor(job).showContext;
}

export function theatreKeyForJob(job: Job): string {
  const c = job.config;
  const code = String(c.venue_code ?? "").trim();
  if (code) return code.toUpperCase();
  const name = theatreNameForJob(job);
  return name.toLowerCase().replace(/\s+/g, "-") || job.id;
}

export function theatreNameForJob(job: Job): string {
  const c = job.config;
  const ctx = showContext(job);
  const fromCtx = String(ctx.venue_name ?? "").trim();
  if (fromCtx) return fromCtx;
  const label = String(c.venue_label ?? "").trim();
  if (label) return label;
  const code = String(c.venue_code ?? "").trim();
  if (code) return code;
  const base = job.label.split(" · ")[0]?.trim();
  return base || "Unknown venue";
}

function uniqueNonEmpty(values: string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const v of values) {
    const t = v.trim();
    if (!t || seen.has(t.toLowerCase())) continue;
    seen.add(t.toLowerCase());
    out.push(t);
  }
  return out;
}

function joinLimited(parts: string[], max = 3): string {
  if (!parts.length) return "—";
  if (parts.length <= max) return parts.join(", ");
  return `${parts.slice(0, max).join(", ")} +${parts.length - max}`;
}

function normalizeLanguageLabel(raw: string): string {
  const t = raw.trim();
  if (!t) return "";
  const lower = t.toLowerCase();
  if (lower === "tel" || lower === "te") return "Telugu";
  if (lower === "hin" || lower === "hi") return "Hindi";
  if (lower === "eng" || lower === "en") return "English";
  if (lower === "tam" || lower === "ta") return "Tamil";
  if (lower === "kan" || lower === "kn") return "Kannada";
  if (lower === "mal" || lower === "ml") return "Malayalam";
  return t.charAt(0).toUpperCase() + t.slice(1);
}

function languageKeyFromLabel(label: string): string {
  return label.trim().toLowerCase().replace(/\s+/g, "-") || "other";
}

function inferLanguageFromText(text: string): string | null {
  const t = text.toLowerCase();
  if (/\btelugu\b|\(tel\)|\btel\b/.test(t)) return "Telugu";
  if (/\bhindi\b|\(hin\)|\bhin\b/.test(t)) return "Hindi";
  if (/\benglish\b|\(eng\)/.test(t)) return "English";
  if (/\btamil\b|\(tam\)/.test(t)) return "Tamil";
  if (/\bkannada\b|\(kan\)/.test(t)) return "Kannada";
  if (/\bmalayalam\b|\(mal\)/.test(t)) return "Malayalam";
  return null;
}

export function parseShowTimeToMinutes(label: string | undefined | null): number {
  if (!label) return 9999;
  const s = label.trim();
  if (!s || s.includes("showtime")) return 9999;

  const twelve = s.match(/^(\d{1,2}):(\d{2})\s*(AM|PM)$/i);
  if (twelve) {
    let h = parseInt(twelve[1]!, 10);
    const m = parseInt(twelve[2]!, 10);
    const ap = twelve[3]!.toUpperCase();
    if (ap === "PM" && h < 12) h += 12;
    if (ap === "AM" && h === 12) h = 0;
    return h * 60 + m;
  }

  const twentyFour = s.match(/^(\d{1,2}):(\d{2})$/);
  if (twentyFour) {
    return parseInt(twentyFour[1]!, 10) * 60 + parseInt(twentyFour[2]!, 10);
  }

  return 9999;
}

function languagesFromShows(shows: ShowRecord[]): string[] {
  return uniqueNonEmpty(
    shows.map((s) => normalizeLanguageLabel(s.language)).filter(Boolean)
  );
}

function primaryLanguageForJob(job: Job, shows: ShowRecord[]): { key: string; label: string } {
  const langs = languagesFromShows(shows);
  if (langs.length === 1) {
    return { key: languageKeyFromLabel(langs[0]!), label: langs[0]! };
  }
  if (langs.length > 1) {
    const counts = new Map<string, number>();
    for (const s of shows) {
      const L = normalizeLanguageLabel(s.language);
      if (!L) continue;
      counts.set(L, (counts.get(L) ?? 0) + 1);
    }
    let best = langs[0]!;
    let bestN = 0;
    for (const [L, n] of counts) {
      if (n > bestN) {
        bestN = n;
        best = L;
      }
    }
    return { key: languageKeyFromLabel(best), label: best };
  }

  if (isSeatLayoutJob(job)) {
    const ctx = showContext(job);
    const fromCtx = normalizeLanguageLabel(ctx.language ?? "");
    if (fromCtx) {
      return { key: languageKeyFromLabel(fromCtx), label: fromCtx };
    }
    const inferred =
      inferLanguageFromText(ctx.event_title ?? "") ||
      inferLanguageFromText(ctx.event_name ?? "") ||
      inferLanguageFromText(job.label);
    if (inferred) {
      return { key: languageKeyFromLabel(inferred), label: inferred };
    }
  }

  return { key: "other", label: "Other" };
}

function sortMinutesForJob(job: Job, shows: ShowRecord[], timeLabels: string[]): number {
  if (isSeatLayoutJob(job)) {
    const ctx = showContext(job);
    const m = parseShowTimeToMinutes(ctx.show_time);
    if (m < 9999) return m;
  }
  if (timeLabels.length === 1) {
    return parseShowTimeToMinutes(timeLabels[0]);
  }
  if (shows.length) {
    let min = 9999;
    for (const s of shows) {
      min = Math.min(min, parseShowTimeToMinutes(s.show_time_label));
    }
    return min;
  }
  return 9999;
}

export function jobListDisplay(job: Job): JobListDisplay {
  const dates = job.config.dates as string[] | undefined;
  const dateCode = dates?.[0] ?? null;
  const dateLabel = dateCode ? formatBmsDateCodeShort(dateCode) : "—";
  const seat = isSeatLayoutJob(job);
  const { shows } = extractShowtimes(job);
  const langs = languagesFromShows(shows);
  const { key: languageKey, label: primaryLanguage } = primaryLanguageForJob(job, shows);

  if (seat) {
    const ctx = showContext(job);
    const title =
      String(ctx.event_title ?? "").trim() ||
      job.discovered_movies[0] ||
      job.label.split(" · ")[0]?.trim() ||
      job.label;
    const time = String(ctx.show_time ?? "").trim();
    const langLabel =
      primaryLanguage !== "Other"
        ? primaryLanguage
        : normalizeLanguageLabel(ctx.language ?? "") || "—";
    return {
      theatreKey: theatreKeyForJob(job),
      theatreName: theatreNameForJob(job),
      dateCode,
      dateLabel,
      languageLabel: langLabel,
      languageKey,
      languageGroupLabel: primaryLanguage,
      timeLabel: time || "—",
      sortMinutes: sortMinutesForJob(job, shows, time ? [time] : []),
      title,
      kindLabel: "Seat releases",
    };
  }

  const formats = uniqueNonEmpty(shows.map((s) => s.format).filter(Boolean));
  const languageLabel =
    langs.length || formats.length
      ? [joinLimited(langs.length ? langs : [primaryLanguage], 2), joinLimited(formats, 2)]
          .filter((x) => x !== "—")
          .join(" · ") || primaryLanguage
      : primaryLanguage;

  const times = uniqueNonEmpty(shows.map((s) => s.show_time_label).filter(Boolean));
  times.sort(
    (a, b) =>
      parseShowTimeToMinutes(a) - parseShowTimeToMinutes(b) ||
      a.localeCompare(b, undefined, { numeric: true })
  );
  const timeLabel =
    times.length === 0 ? "—" : times.length === 1 ? times[0]! : `${times.length} showtimes`;

  let title = job.discovered_movies[0];
  if (!title && shows.length) {
    const titles = uniqueNonEmpty(shows.map((s) => s.movie_title));
    title = titles.length === 1 ? titles[0]! : titles[0];
  }
  if (!title) {
    title = job.label.split(" · ")[0]?.trim() || job.label;
  }

  return {
    theatreKey: theatreKeyForJob(job),
    theatreName: theatreNameForJob(job),
    dateCode,
    dateLabel,
    languageLabel,
    languageKey,
    languageGroupLabel: primaryLanguage,
    timeLabel,
    sortMinutes: sortMinutesForJob(job, shows, times),
    title,
    kindLabel: "New showtimes",
  };
}

export interface TimeJobGroup {
  timeKey: string;
  timeLabel: string;
  sortMinutes: number;
  jobs: Job[];
}

export interface LanguageJobGroup {
  languageKey: string;
  languageLabel: string;
  timeGroups: TimeJobGroup[];
}

export interface TheatreJobGroup {
  theatreKey: string;
  theatreName: string;
  languageGroups: LanguageJobGroup[];
}

function compareLanguageKeys(a: string, b: string): number {
  const ia = LANGUAGE_ORDER.indexOf(a);
  const ib = LANGUAGE_ORDER.indexOf(b);
  if (ia >= 0 && ib >= 0) return ia - ib;
  if (ia >= 0) return -1;
  if (ib >= 0) return 1;
  if (a === "other") return 1;
  if (b === "other") return -1;
  return a.localeCompare(b);
}

function sortJobsInTimeGroup(jobs: Job[]): Job[] {
  return [...jobs].sort((a, b) => {
    const da = jobListDisplay(a);
    const db = jobListDisplay(b);
    const dateCmp = (da.dateCode ?? "").localeCompare(db.dateCode ?? "");
    if (dateCmp !== 0) return dateCmp;
    if (da.sortMinutes !== db.sortMinutes) return da.sortMinutes - db.sortMinutes;
    return da.title.localeCompare(db.title);
  });
}

/** Theatre → language (Telugu, Hindi, …) → show time → trackers. */
export function groupJobsByTheatre(jobs: Job[]): TheatreJobGroup[] {
  const theatreMap = new Map<string, TheatreJobGroup>();

  for (const job of jobs) {
    const meta = jobListDisplay(job);
    let theatre = theatreMap.get(meta.theatreKey);
    if (!theatre) {
      theatre = {
        theatreKey: meta.theatreKey,
        theatreName: meta.theatreName,
        languageGroups: [],
      };
      theatreMap.set(meta.theatreKey, theatre);
    }

    let langGroup = theatre.languageGroups.find((g) => g.languageKey === meta.languageKey);
    if (!langGroup) {
      langGroup = {
        languageKey: meta.languageKey,
        languageLabel: meta.languageGroupLabel,
        timeGroups: [],
      };
      theatre.languageGroups.push(langGroup);
    }

    const timeKey = meta.timeLabel === "—" ? "unknown" : meta.timeLabel;
    let timeGroup = langGroup.timeGroups.find((g) => g.timeKey === timeKey);
    if (!timeGroup) {
      timeGroup = {
        timeKey,
        timeLabel: meta.timeLabel,
        sortMinutes: meta.sortMinutes,
        jobs: [],
      };
      langGroup.timeGroups.push(timeGroup);
    }
    timeGroup.jobs.push(job);
  }

  for (const theatre of theatreMap.values()) {
    for (const lang of theatre.languageGroups) {
      for (const tg of lang.timeGroups) {
        tg.jobs = sortJobsInTimeGroup(tg.jobs);
      }
      lang.timeGroups.sort((a, b) => {
        if (a.sortMinutes !== b.sortMinutes) return a.sortMinutes - b.sortMinutes;
        return a.timeLabel.localeCompare(b.timeLabel, undefined, { numeric: true });
      });
    }
    theatre.languageGroups.sort((a, b) =>
      compareLanguageKeys(a.languageKey, b.languageKey)
    );
  }

  return [...theatreMap.values()].sort((a, b) =>
    a.theatreName.localeCompare(b.theatreName, undefined, { sensitivity: "base" })
  );
}
