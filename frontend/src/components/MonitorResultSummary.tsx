import type { Job, LastResult, SeatAlertRecord, SeatCheckResultPayload } from "@/types/job";
import { formatBmsDateCode, formatDateTime } from "@/lib/datetime";
import { isSeatLayoutJob } from "@/lib/trackerKind";
import { KeyValueList, SectionTitle } from "./KeyValueList";
import { ShowtimeGrid } from "./ShowtimeGrid";

function discoverySummary(lr: Extract<LastResult, { phase: "discovery" }>) {
  if (lr.tracker_type === "seat_layout" || lr.sections?.length) {
    return (
      <KeyValueList
        items={[
          { label: "Phase", value: "Section discovery" },
          { label: "Price sections", value: String(lr.section_count ?? lr.sections?.length ?? 0) },
          {
            label: "Show",
            value: lr.show_context?.event_title ?? "—",
          },
        ]}
      />
    );
  }
  return (
    <>
      <KeyValueList
        items={[
          { label: "Phase", value: "Initial discovery" },
          { label: "Showtimes", value: String(lr.show_count ?? lr.shows?.length ?? 0) },
          {
            label: "Movies",
            value: lr.movies?.length ? lr.movies.join(", ") : "—",
          },
        ]}
      />
      {lr.shows?.length ? (
        <div className="mt-4">
          <ShowtimeGrid
            shows={lr.shows}
            addedKeys={new Set()}
            movies={lr.movies ?? []}
          />
        </div>
      ) : null}
    </>
  );
}

function seatMonitorSummary(lr: Extract<LastResult, { phase: "monitor" }>) {
  const results = (lr.results ?? []) as SeatCheckResultPayload[];
  if (!results.length) return <p className="text-sm text-muted">No poll results yet.</p>;

  return (
    <div className="space-y-3">
      {[...results].reverse().map((r, idx) => (
        <div key={`${r.scope}-${r.fetched_at}-${idx}`} className="rounded-xl ring-1 ring-border">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
            <span className="font-semibold">Session {r.scope}</span>
            <span className="text-xs text-muted">{formatDateTime(r.fetched_at)}</span>
          </div>
          <div className="p-4">
            <KeyValueList
              className="ring-0"
              items={[
                { label: "Outcome", value: r.fetch_failed ? "Failed" : "Success" },
                r.fetch_error
                  ? { label: "Error", value: r.fetch_error }
                  : { label: "Error", value: null },
                { label: "Available (selected)", value: String(r.available_count ?? 0) },
                {
                  label: "New seats",
                  value: r.added?.length ? String(r.added.length) : "None",
                },
                {
                  label: "Baseline",
                  value: r.baseline_established ? "Set this run" : "Unchanged",
                },
              ]}
            />
            {r.added?.length ? (
              <div className="mt-4 border-t border-border pt-4">
                <SectionTitle>New seats this check</SectionTitle>
                <ul className="mt-2 space-y-2 text-sm">
                  {r.added.map((s: SeatAlertRecord) => (
                    <li key={s.seat_key} className="rounded-lg bg-zinc-900/60 px-3 py-2">
                      <span className="font-medium">{s.section_name}</span>
                      {" · "}
                      Row {s.row} · Seat {s.seat}
                      {s.price ? ` · ₹${s.price.replace(/^₹/, "")}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  );
}

function monitorSummary(lr: Extract<LastResult, { phase: "monitor" }>) {
  const first = lr.results?.[0];
  if (first && "available_count" in first) {
    return seatMonitorSummary(lr);
  }
  const results = (lr.results ?? []) as import("@/types/job").CheckResultPayload[];
  if (!results.length) return <p className="text-sm text-muted">No poll results yet.</p>;

  return (
    <div className="space-y-3">
      {[...results].reverse().map((r, idx) => (
        <div key={`${r.date_code}-${r.fetched_at}-${idx}`} className="rounded-xl ring-1 ring-border">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
            <span className="font-semibold">{formatBmsDateCode(r.date_code)}</span>
            <span className="text-xs text-muted">{formatDateTime(r.fetched_at)}</span>
          </div>
          <div className="p-4">
            <KeyValueList
              className="ring-0"
              items={[
                { label: "Outcome", value: r.fetch_failed ? "Failed" : "Success" },
                r.fetch_error
                  ? { label: "Error", value: r.fetch_error }
                  : { label: "Error", value: null },
                { label: "Showtimes", value: String(r.shows?.length ?? 0) },
                {
                  label: "New slots",
                  value: r.added?.length ? String(r.added.length) : "None",
                },
                {
                  label: "Baseline",
                  value: r.baseline_established ? "Set this run" : "Unchanged",
                },
              ]}
            />
            {r.added?.length ? (
              <div className="mt-4 border-t border-border pt-4">
                <SectionTitle>New showtimes this check</SectionTitle>
                <ShowtimeGrid
                  shows={r.added}
                  addedKeys={new Set(r.added.map((s) => s.show_key))}
                  movies={[...new Set(r.added.map((s) => s.movie_title))]}
                  compact
                />
              </div>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  );
}

export function MonitorResultSummary({ job }: { job: Job }) {
  const lr = job.last_result;
  if (!lr) return <p className="text-sm text-muted">No scrape data yet.</p>;

  if (lr.phase === "discovery") {
    if (isSeatLayoutJob(job)) {
      return discoverySummary({ ...lr, tracker_type: "seat_layout" });
    }
    return discoverySummary(lr);
  }
  if (lr.phase === "monitor") {
    if (isSeatLayoutJob(job) || lr.tracker_type === "seat_layout") {
      return seatMonitorSummary(lr);
    }
    return monitorSummary(lr);
  }
  return <p className="text-sm text-muted">Unknown result shape.</p>;
}
