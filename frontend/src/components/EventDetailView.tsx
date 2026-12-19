import type { JobEvent } from "../types/job";
import { formatBmsDateCode, formatPollInterval } from "../lib/datetime";
import { KeyValueList } from "./KeyValueList";

export function EventDetailView({ event }: { event: JobEvent }) {
  const d = event.detail;
  if (!d || !Object.keys(d).length) return null;

  if (event.phase === "discover_completed") {
    const movies = d.movies as string[] | undefined;
    return (
      <KeyValueList
        items={[
          { label: "Showtimes", value: String(d.show_count ?? "—") },
          {
            label: "Movies",
            value: movies?.length ? movies.join(", ") : "—",
          },
        ]}
      />
    );
  }

  if (event.phase === "monitoring_started") {
    const sec = d.interval_seconds as number | undefined;
    return (
      <KeyValueList
        items={[{ label: "Interval", value: sec ? formatPollInterval(sec) : "—" }]}
      />
    );
  }

  if (event.phase === "check_completed" || event.phase === "check_failed") {
    const added = d.added_show_keys as string[] | undefined;
    return (
      <KeyValueList
        items={[
          { label: "Show date", value: formatBmsDateCode(String(d.date_code ?? "")) },
          { label: "Showtimes seen", value: String(d.show_count ?? "—") },
          { label: "New slots", value: String(d.added_count ?? 0) },
          {
            label: "Baseline",
            value: d.baseline_established ? "Just set (no alert)" : "Already tracking",
          },
          added?.length
            ? { label: "New keys", value: `${added.length} slot(s) added` }
            : { label: "New keys", value: "None" },
        ]}
      />
    );
  }

  return (
    <KeyValueList
      items={Object.entries(d).map(([k, v]) => ({
        label: k.replace(/_/g, " "),
        value:
          Array.isArray(v) ? v.join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v),
      }))}
    />
  );
}
