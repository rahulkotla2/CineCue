import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { formatDateTime, formatPollInterval, formatRelative } from "@/lib/datetime";
import { extractSeatMonitor } from "@/lib/seatMonitor";
import { extractShowtimes } from "@/lib/showtimes";
import { isSeatLayoutJob } from "@/lib/trackerKind";
import { EventTimeline } from "./EventTimeline";
import { JobCardActions } from "./JobCard";
import { JobConfigSummary } from "./JobConfigSummary";
import { JobOverviewStrip } from "./JobOverviewStrip";
import { MonitorResultSummary } from "./MonitorResultSummary";
import { NotificationList } from "./NotificationList";
import { SeatMonitorBoard } from "./SeatMonitorBoard";
import { ShowtimesBoard } from "./ShowtimeGrid";
import { StatusBadge } from "./StatusBadge";
import { SectionTitle } from "./KeyValueList";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/tabs";

export function JobDetailPanel({
  jobId,
  onClose,
}: {
  jobId: string;
  onClose: () => void;
}) {
  const [devMode, setDevMode] = useState(
    () => new URLSearchParams(window.location.search).get("dev") === "1"
  );

  const jobQuery = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.getJob(jobId),
    refetchInterval: 5000,
  });

  const eventsQuery = useQuery({
    queryKey: ["events", jobId],
    queryFn: () => api.getJobEvents(jobId),
    refetchInterval: 5000,
  });

  const job = jobQuery.data;
  if (jobQuery.isLoading || !job) {
    return <p className="py-10 text-center text-sm text-muted">Loading tracker…</p>;
  }

  const seatTracker = isSeatLayoutJob(job);
  const seatSnapshot = seatTracker ? extractSeatMonitor(job) : null;

  const {
    shows,
    addedKeys,
    baselineKeys,
    movies,
    showDateCode,
    lastFetchedAt,
    baselineEstablished,
  } = extractShowtimes(job);

  const primaryTab = seatTracker ? "seats" : "showtimes";

  return (
    <div className="flex min-h-0 flex-col gap-0 sm:gap-5">
      <header className="shrink-0 space-y-3 pb-4 sm:pb-0">
        <h2 className="pr-11 text-base font-bold leading-snug tracking-tight text-foreground sm:pr-8 sm:text-xl">
          {job.label}
        </h2>
        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-2 sm:gap-y-1">
          <StatusBadge status={job.status} label={job.status_label} />
          <p className="text-xs leading-relaxed text-muted">
            <span className="sm:hidden">
              {formatPollInterval(job.interval_seconds)} · Created{" "}
              {formatRelative(job.created_at)}
            </span>
            <span className="hidden sm:inline">
              {formatPollInterval(job.interval_seconds)} when running · Created{" "}
              {formatDateTime(job.created_at)}
            </span>
          </p>
        </div>
      </header>

      <div className="shrink-0 pb-4">
        <JobOverviewStrip job={job} />
      </div>

      <Tabs defaultValue={primaryTab} className="flex min-h-0 flex-1 flex-col">
        <TabsList className="sticky top-0 z-10 shrink-0 bg-card/95 backdrop-blur-md supports-[backdrop-filter]:bg-card/80">
          <TabsTrigger value={primaryTab} className="py-2.5 text-xs sm:text-sm">
            {seatTracker ? "Seats" : "Showtimes"}
          </TabsTrigger>
          <TabsTrigger value="activity" className="py-2.5 text-xs sm:text-sm">
            Activity
          </TabsTrigger>
          <TabsTrigger value="details" className="py-2.5 text-xs sm:text-sm">
            Details
          </TabsTrigger>
        </TabsList>

        <TabsContent value="seats" className="mt-3 sm:mt-4">
          {seatSnapshot ? (
            <SeatMonitorBoard job={job} snapshot={seatSnapshot} />
          ) : null}
        </TabsContent>

        <TabsContent value="showtimes" className="mt-3 sm:mt-4">
          <ShowtimesBoard
            shows={shows}
            addedKeys={addedKeys}
            baselineKeys={baselineKeys}
            movies={movies}
            showDateCode={showDateCode}
            lastFetchedAt={lastFetchedAt}
            baselineEstablished={baselineEstablished}
          />
        </TabsContent>

        <TabsContent value="activity" className="mt-3 sm:mt-4">
          <EventTimeline events={eventsQuery.data ?? []} showRawDetail={devMode} />
        </TabsContent>

        <TabsContent value="details" className="mt-3 space-y-1 sm:mt-4">
          <label className="mb-4 flex cursor-pointer items-center gap-2.5 rounded-lg bg-zinc-900/40 px-3 py-2.5 text-xs text-muted ring-1 ring-border">
            <input
              type="checkbox"
              className="size-4 rounded border-border accent-primary"
              checked={devMode}
              onChange={(e) => setDevMode(e.target.checked)}
            />
            Developer: show raw JSON
          </label>

          <SectionTitle>Settings</SectionTitle>
          <JobConfigSummary job={job} />

          <SectionTitle>{seatTracker ? "Latest poll" : "Latest scrape"}</SectionTitle>
          <MonitorResultSummary job={job} />

          <SectionTitle>Telegram</SectionTitle>
          <NotificationList items={job.notifications ?? []} />

          {devMode ? (
            <>
              <SectionTitle>Raw last result</SectionTitle>
              <pre className="max-h-48 overflow-auto rounded-xl bg-zinc-950 p-4 font-mono text-[11px] text-muted ring-1 ring-border">
                {JSON.stringify(job.last_result, null, 2)}
              </pre>
              <SectionTitle>Raw config</SectionTitle>
              <pre className="max-h-48 overflow-auto rounded-xl bg-zinc-950 p-4 font-mono text-[11px] text-muted ring-1 ring-border">
                {JSON.stringify(job.config, null, 2)}
              </pre>
            </>
          ) : null}

          <SectionTitle>Source</SectionTitle>
          <a
            className="break-all text-sm font-medium text-primary hover:underline"
            href={job.source_url}
            target="_blank"
            rel="noreferrer"
          >
            {job.source_url}
          </a>
        </TabsContent>
      </Tabs>

      <div className="sticky bottom-0 z-20 -mx-5 mt-4 shrink-0 border-t border-border bg-card/95 px-5 py-3 backdrop-blur-md supports-[backdrop-filter]:bg-card/90 sm:static sm:mx-0 sm:mt-5 sm:border-0 sm:bg-transparent sm:p-0 sm:backdrop-blur-none">
        <JobCardActions job={job} onDeleted={onClose} />
      </div>
    </div>
  );
}
