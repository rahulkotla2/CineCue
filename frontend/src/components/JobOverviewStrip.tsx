import type { Job } from "@/types/job";
import {
  formatBmsDateCode,
  formatPollInterval,
  formatRelative,
  formatRelativeWithAbsolute,
} from "@/lib/datetime";
import { extractSeatMonitor } from "@/lib/seatMonitor";
import { extractShowtimes } from "@/lib/showtimes";
import { isSeatLayoutJob } from "@/lib/trackerKind";
import { SectionAvailabilitySummary } from "./SeatAvailabilitySummary";
import { cn } from "@/lib/utils";

export function JobOverviewStrip({ job }: { job: Job }) {
  const seat = isSeatLayoutJob(job);

  if (seat) {
    const snap = extractSeatMonitor(job);
    const cells = [
      {
        label: "Show date",
        value: snap.showDateCode ? formatBmsDateCode(snap.showDateCode) : "—",
        wide: false,
      },
      {
        label: "Available",
        value: snap.hasPollData ? String(snap.totalAvailable) : "—",
        wide: false,
      },
      {
        label: "New seats",
        value: snap.addedSeats.length ? String(snap.addedSeats.length) : "None",
        highlight: snap.addedSeats.length > 0,
        wide: false,
      },
      {
        label: "Poll",
        value: formatPollInterval(job.interval_seconds),
        wide: false,
      },
      {
        label: "Current (by section)",
        seatSummary: true,
        wide: true,
      },
      {
        label: "Last check",
        valueMobile: job.last_check_at
          ? formatRelative(job.last_check_at)
          : "No checks yet",
        valueDesktop: formatRelativeWithAbsolute(job.last_check_at),
        wide: true,
      },
    ];

    return (
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-2">
        {cells.map((c) => (
          <div
            key={c.label}
            className={cn(
              "rounded-xl bg-zinc-900/60 px-3.5 py-3 ring-1 ring-border sm:px-3 sm:py-2.5",
              c.wide && "col-span-2 sm:col-span-4"
            )}
          >
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              {c.label}
            </p>
            {"seatSummary" in c && c.seatSummary ? (
              <div className="mt-1">
                {snap.hasPollData ? (
                  <SectionAvailabilitySummary
                    sections={snap.availableBySection}
                    totalAvailable={snap.totalAvailable}
                    maxInline={3}
                  />
                ) : (
                  <p className="text-sm text-muted">
                    {snap.monitoredSectionCount
                      ? `${snap.monitoredSectionCount} section(s) · pending first check`
                      : "—"}
                  </p>
                )}
              </div>
            ) : "valueMobile" in c ? (
              <>
                <p className="mt-1 text-sm font-semibold leading-snug text-foreground sm:hidden">
                  {c.valueMobile}
                </p>
                <p className="mt-1 hidden text-sm font-semibold leading-snug text-foreground sm:block">
                  {c.valueDesktop}
                </p>
              </>
            ) : (
              <p
                className={cn(
                  "mt-1 text-sm font-semibold leading-snug",
                  c.highlight && "text-emerald-400",
                  !c.highlight && "text-foreground"
                )}
              >
                {c.value}
              </p>
            )}
          </div>
        ))}
      </div>
    );
  }

  const { shows, addedKeys, baselineKeys, showDateCode } = extractShowtimes(job);

  const cells = [
    {
      label: "Show date",
      value: showDateCode ? formatBmsDateCode(showDateCode) : "—",
      wide: false,
    },
    {
      label: "Current",
      value: shows.length ? String(baselineKeys.size || shows.length) : "—",
      wide: false,
    },
    {
      label: "New slots",
      value: addedKeys.size ? String(addedKeys.size) : "None",
      highlight: addedKeys.size > 0,
      wide: false,
    },
    {
      label: "Poll",
      value: formatPollInterval(job.interval_seconds),
      wide: false,
    },
    {
      label: "Last check",
      valueMobile: job.last_check_at
        ? formatRelative(job.last_check_at)
        : "No checks yet",
      valueDesktop: formatRelativeWithAbsolute(job.last_check_at),
      wide: true,
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-2">
      {cells.map((c) => {
        const value = "value" in c && c.value !== undefined ? c.value : null;
        return (
          <div
            key={c.label}
            className={cn(
              "rounded-xl bg-zinc-900/60 px-3.5 py-3 ring-1 ring-border sm:px-3 sm:py-2.5",
              c.wide && "col-span-2 sm:col-span-4"
            )}
          >
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              {c.label}
            </p>
            {"valueMobile" in c ? (
              <>
                <p className="mt-1 text-sm font-semibold leading-snug text-foreground sm:hidden">
                  {c.valueMobile}
                </p>
                <p className="mt-1 hidden text-sm font-semibold leading-snug text-foreground sm:block">
                  {c.valueDesktop}
                </p>
              </>
            ) : (
              <p
                className={cn(
                  "mt-1 text-sm font-semibold leading-snug",
                  c.highlight && "text-emerald-400",
                  !c.highlight && "text-foreground",
                  c.label === "Show date" && "text-xs sm:text-sm"
                )}
              >
                {value}
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}
