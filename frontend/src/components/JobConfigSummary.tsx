import type { Job } from "../types/job";
import { formatBmsDateCode, formatPollInterval } from "../lib/datetime";
import {
  extractSeatMonitor,
  monitoredSectionKeys,
  sectionCatalog,
} from "../lib/seatMonitor";
import { isSeatLayoutJob } from "../lib/trackerKind";
import { MonitoredSectionsField } from "./SeatAvailabilitySummary";
import { KeyValueList } from "./KeyValueList";

export function JobConfigSummary({ job }: { job: Job }) {
  const c = job.config;
  const dates = c.dates as string[] | undefined;
  const telegram = (c.notifications as { telegram?: { enabled?: boolean } })?.telegram;
  const seat = isSeatLayoutJob(job);

  if (seat) {
    const snap = extractSeatMonitor(job);
    const ctx = snap.showContext;
    const catalog = sectionCatalog(job).filter((s) => {
      const keys = monitoredSectionKeys(job);
      return !keys.length || keys.includes(s.monitor_key);
    });
    const sectionRows = catalog.map((s) => ({
      monitor_key: s.monitor_key,
      name: s.name,
      price: String(s.price ?? s.price_label ?? ""),
      availableCount: 0,
    }));

    return (
      <KeyValueList
        items={[
          { label: "Tracker type", value: "Seat releases" },
          { label: "Event", value: ctx.event_title || String(c.event_code ?? "—") },
          { label: "Show time", value: ctx.show_time || "—" },
          { label: "Venue", value: ctx.venue_name || String(c.venue_label ?? c.venue_code ?? "—") },
          { label: "Session", value: String(c.session_id ?? "—") },
          { label: "Region", value: String(c.region_code ?? "—") },
          {
            label: "Show date",
            value: dates?.[0] ? formatBmsDateCode(dates[0]) : "—",
          },
          {
            label: "Monitored sections",
            value: catalog.length ? (
              <MonitoredSectionsField sections={sectionRows} maxNames={4} />
            ) : (
              "—"
            ),
          },
          { label: "Poll interval", value: formatPollInterval(job.interval_seconds) },
          {
            label: "Telegram alerts",
            value: telegram?.enabled ? "Enabled" : "Off",
          },
          { label: "Tracker ID", value: job.id },
        ]}
      />
    );
  }

  return (
    <KeyValueList
      items={[
        { label: "Tracker type", value: "New showtimes" },
        { label: "Venue", value: String(c.venue_label ?? c.venue_code ?? "—") },
        { label: "Venue code", value: String(c.venue_code ?? "—") },
        { label: "Region", value: String(c.region_code ?? "—") },
        {
          label: "Show date",
          value: dates?.[0] ? formatBmsDateCode(dates[0]) : "—",
        },
        { label: "Poll interval", value: formatPollInterval(job.interval_seconds) },
        {
          label: "Telegram alerts",
          value: telegram?.enabled ? "Enabled" : "Off",
        },
        { label: "Tracker ID", value: job.id },
      ]}
    />
  );
}
