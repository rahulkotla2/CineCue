import { useState } from "react";
import { LayoutGrid } from "lucide-react";
import type { Job } from "@/types/job";
import { formatBmsDateCode, formatRelative } from "@/lib/datetime";
import type { SeatMonitorSnapshot } from "@/lib/seatMonitor";
import { SectionAvailabilityList } from "./SeatAvailabilitySummary";
import { SeatSectionSummaryCard } from "./SeatSectionSummaryCard";
import { TheatreSeatMap } from "./TheatreSeatMap";
import { Button } from "./ui/button";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "./ui/dialog";

function SeatRow({
  seat,
  isNew,
}: {
  seat: import("@/types/job").SeatAlertRecord;
  isNew: boolean;
}) {
  return (
    <li
      className={
        isNew
          ? "flex flex-col gap-1 border-b border-border bg-emerald-500/10 px-4 py-2.5 last:border-0 sm:flex-row sm:items-center sm:justify-between"
          : "flex flex-col gap-1 border-b border-border px-4 py-2.5 last:border-0 sm:flex-row sm:items-center sm:justify-between"
      }
    >
      <div>
        <span className="text-sm font-semibold text-foreground">
          Row {seat.row} · Seat {seat.seat}
        </span>
        <p className="text-xs text-muted">{seat.section_name}</p>
      </div>
      <a
        className="text-sm font-semibold text-primary hover:underline"
        href={seat.booking_url}
        target="_blank"
        rel="noreferrer"
      >
        Book
      </a>
    </li>
  );
}

export function SeatMonitorBoard({
  job,
  snapshot,
}: {
  job: Job;
  snapshot: SeatMonitorSnapshot;
}) {
  const [mapOpen, setMapOpen] = useState(false);
  const ctx = snapshot.showContext;
  const addedKeys = new Set(snapshot.addedSeats.map((s) => s.seat_key));

  if (snapshot.fetchFailed && snapshot.lastPoll) {
    return (
      <div className="rounded-xl bg-red-500/10 px-4 py-6 text-center ring-1 ring-red-500/25">
        <p className="text-sm font-medium text-red-300">Last check failed</p>
        <p className="mt-1 text-xs text-red-400/90">{snapshot.fetchError ?? job.last_error}</p>
      </div>
    );
  }

  if (!snapshot.hasPollData) {
    const catalog = snapshot.availableBySection;
    return (
      <div className="space-y-4">
        <div className="rounded-xl bg-zinc-900/50 px-4 py-6 text-center ring-1 ring-border">
          <p className="text-sm font-medium text-foreground">Waiting for first seat check</p>
          <p className="mt-1 text-xs text-muted">
            {job.status === "running"
              ? "The next poll will load availability for your selected sections."
              : "Start monitoring to baseline seats and watch for cancellations."}
          </p>
        </div>
        {catalog.length > 0 ? (
          <section>
            <h3 className="mb-2 text-sm font-semibold text-foreground">Monitored sections</h3>
            <div className="rounded-xl ring-1 ring-border">
              <SectionAvailabilityList sections={catalog} className="p-4" />
            </div>
          </section>
        ) : null}
      </div>
    );
  }

  const hallTitle =
    ctx.event_title?.trim() ||
    [ctx.show_time, ctx.venue_name].filter(Boolean).join(" · ") ||
    "Full hall map";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-xl bg-zinc-900/60 px-4 py-3 ring-1 ring-border sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          {ctx.event_title ? (
            <p className="truncate text-sm font-semibold text-foreground">{ctx.event_title}</p>
          ) : null}
          <p className="text-xs text-muted">
            {[
              snapshot.showDateCode ? formatBmsDateCode(snapshot.showDateCode) : null,
              ctx.show_time,
              ctx.venue_name,
              snapshot.monitoredSectionCount
                ? `${snapshot.monitoredSectionCount} section(s) watched`
                : null,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <div className="flex flex-col items-stretch gap-2 sm:items-end">
          <Button
            type="button"
            variant="secondary"
            className="h-9 gap-2"
            onClick={() => setMapOpen(true)}
            disabled={!snapshot.layoutSeats.length}
          >
            <LayoutGrid className="h-4 w-4" aria-hidden />
            Full hall map
          </Button>
          <div className="text-left sm:text-right">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              Last fetch
            </p>
            <p className="text-sm text-muted">
              {snapshot.lastFetchedAt ? formatRelative(snapshot.lastFetchedAt) : "—"}
            </p>
            {snapshot.baselineEstablished ? (
              <p className="text-xs text-muted-foreground">
                Baseline active — alerts on newly available seats only
              </p>
            ) : null}
          </div>
        </div>
      </div>

      {snapshot.layoutSeats.length === 0 ? (
        <div className="rounded-xl bg-amber-500/10 px-4 py-3 text-sm text-amber-200 ring-1 ring-amber-500/25">
          Hall layout missing from the last poll. Click <strong>Check now</strong> once to load the
          complete theatre map (all sections, including ones you are not monitoring).
        </div>
      ) : null}

      <section>
        <h3 className="mb-1 text-sm font-semibold text-foreground">
          Monitored sections ({snapshot.totalAvailable} available)
        </h3>
        <p className="mb-3 text-xs text-muted">
          Counts and new releases only — open <strong>Full hall map</strong> to see distance from
          the screen.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          {snapshot.availableBySection.map((sec) => (
            <SeatSectionSummaryCard
              key={sec.monitor_key}
              name={sec.name}
              price={sec.price}
              availableCount={sec.availableCount}
              newSeats={snapshot.addedSeats.filter(
                (a) => a.section_monitor_key === sec.monitor_key
              )}
            />
          ))}
        </div>
      </section>

      {snapshot.addedSeats.length > 0 ? (
        <section>
          <h3 className="mb-3 text-sm font-semibold text-emerald-400">
            New on last check ({snapshot.addedSeats.length})
          </h3>
          <ul className="overflow-hidden rounded-xl ring-1 ring-border">
            {snapshot.addedSeats.map((s) => (
              <SeatRow key={s.seat_key} seat={s} isNew />
            ))}
          </ul>
          {snapshot.layoutSeats.length > 0 ? (
            <p className="mt-3 text-xs text-muted">
              New seats are highlighted in yellow on the{" "}
              <button
                type="button"
                className="font-semibold text-primary hover:underline"
                onClick={() => setMapOpen(true)}
              >
                full hall map
              </button>
              .
            </p>
          ) : null}
        </section>
      ) : null}

      <section>
        <h3 className="mb-2 text-sm font-semibold text-foreground">Open on BookMyShow</h3>
        <a
          className="text-sm font-medium text-primary hover:underline"
          href={job.source_url}
          target="_blank"
          rel="noreferrer"
        >
          Seat layout page
        </a>
      </section>

      <Dialog open={mapOpen} onOpenChange={setMapOpen}>
        <DialogContent className="sm:max-w-[900px]" showClose>
          <DialogHeader>
            <DialogTitle>{hallTitle}</DialogTitle>
          </DialogHeader>
          <DialogBody>
            <TheatreSeatMap
              seats={snapshot.layoutSeats}
              areaOrder={snapshot.layoutAreaOrder}
              highlightKeys={addedKeys}
              compact
            />
          </DialogBody>
        </DialogContent>
      </Dialog>
    </div>
  );
}
