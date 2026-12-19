const LOCALE = "en-IN";
const TIME_ZONE = "Asia/Kolkata";

export function parseIso(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** e.g. Wed, 28 Oct 2026, 4:30 pm */
export function formatDateTime(iso: string | null | undefined): string {
  const d = parseIso(iso);
  if (!d) return iso ? String(iso) : "—";
  return d.toLocaleString(LOCALE, {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** e.g. 4:30 pm */
export function formatTime(iso: string | null | undefined): string {
  const d = parseIso(iso);
  if (!d) return "—";
  return d.toLocaleTimeString(LOCALE, {
    timeZone: TIME_ZONE,
    hour: "numeric",
    minute: "2-digit",
  });
}

/** e.g. Wed, 6 Nov 2026 */
export function formatDate(iso: string | null | undefined): string {
  const d = parseIso(iso);
  if (!d) return "—";
  return d.toLocaleDateString(LOCALE, {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** BookMyShow URL date segment YYYYMMDD */
export function formatBmsDateCode(code: string | undefined): string {
  if (!code || code.length !== 8) return code ?? "—";
  const y = parseInt(code.slice(0, 4), 10);
  const m = parseInt(code.slice(4, 6), 10) - 1;
  const day = parseInt(code.slice(6, 8), 10);
  const d = new Date(y, m, day);
  if (Number.isNaN(d.getTime())) return code;
  return d.toLocaleDateString(LOCALE, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

/** Compact chip label e.g. Thu, 6 Nov */
export function formatBmsDateCodeShort(code: string | undefined): string {
  if (!code || code.length !== 8) return code ?? "—";
  const y = parseInt(code.slice(0, 4), 10);
  const m = parseInt(code.slice(4, 6), 10) - 1;
  const day = parseInt(code.slice(6, 8), 10);
  const d = new Date(y, m, day);
  if (Number.isNaN(d.getTime())) return code;
  return d.toLocaleDateString(LOCALE, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

/** BMS ShowDateTime e.g. 202611061900 */
export function formatBmsShowDateTime(raw: string | undefined): string {
  if (!raw || raw.length < 12) return raw ?? "—";
  const y = parseInt(raw.slice(0, 4), 10);
  const m = parseInt(raw.slice(4, 6), 10) - 1;
  const day = parseInt(raw.slice(6, 8), 10);
  const h = parseInt(raw.slice(8, 10), 10);
  const min = parseInt(raw.slice(10, 12), 10);
  const d = new Date(y, m, day, h, min);
  if (Number.isNaN(d.getTime())) return raw;
  return d.toLocaleString(LOCALE, {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatRelative(iso: string | null | undefined): string {
  const d = parseIso(iso);
  if (!d) return "never";
  const sec = Math.round((Date.now() - d.getTime()) / 1000);
  if (sec < 10) return "just now";
  if (sec < 60) return `${sec} seconds ago`;
  if (sec < 3600) return `${Math.floor(sec / 60)} min ago`;
  if (sec < 86400) return `${Math.floor(sec / 3600)} hr ago`;
  if (sec < 604800) return `${Math.floor(sec / 86400)} days ago`;
  return formatDate(iso);
}

/** "5 min ago · 28 Oct, 4:25 pm" */
export function formatRelativeWithAbsolute(iso: string | null | undefined): string {
  if (!iso) return "No checks yet";
  return `${formatRelative(iso)} · ${formatDateTime(iso)}`;
}

export function formatPollInterval(seconds: number): string {
  if (seconds < 60) return `Every ${seconds} seconds`;
  if (seconds % 3600 === 0) {
    const h = seconds / 3600;
    return h === 1 ? "Every hour" : `Every ${h} hours`;
  }
  if (seconds % 60 === 0) {
    const m = seconds / 60;
    return m === 1 ? "Every minute" : `Every ${m} minutes`;
  }
  return `Every ${seconds} seconds`;
}
