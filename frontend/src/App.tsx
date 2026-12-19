import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Radio } from "lucide-react";
import { api } from "@/api/client";
import { JobCard } from "@/components/JobCard";
import { JobDetailDialog } from "@/components/JobDetailDialog";
import { NewTrackerDialog } from "@/components/NewTrackerDialog";
import { groupJobsByTheatre } from "@/lib/jobListMeta";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [newTrackerOpen, setNewTrackerOpen] = useState(false);

  const jobsQuery = useQuery({
    queryKey: ["jobs"],
    queryFn: api.listJobs,
    refetchInterval: 8000,
  });

  const jobs = jobsQuery.data ?? [];

  return (
    <div className="relative min-h-screen">
      <div
        className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_80%_45%_at_50%_-15%,rgba(139,92,246,0.18),transparent)]"
        aria-hidden
      />

      <div className="relative mx-auto flex min-h-screen w-full max-w-2xl flex-col px-4 pb-16 pt-8 sm:px-6">
        <header className="mb-10 text-center sm:mb-12">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/20 ring-1 ring-primary/30">
            <Radio className="h-6 w-6 text-primary" aria-hidden />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            CineCue
          </h1>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted">
            Cinema + cue. Telegram when a showtime or seat opens — that’s your cue to
            book.
          </p>
          <div className="mt-6 flex justify-center">
            <NewTrackerDialog
              open={newTrackerOpen}
              onOpenChange={setNewTrackerOpen}
              onScheduled={(id) => setSelectedId(id)}
            />
          </div>
        </header>

        <main className="flex-1">
          <Card>
            <CardHeader className="text-center sm:text-left">
              <CardTitle>Watching</CardTitle>
              <CardDescription>
                {jobs.length
                  ? `${jobs.length} running — book when Telegram fires`
                  : "Nothing watching yet — add a theatre or a seat map"}
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-2">
              {jobsQuery.isLoading ? (
                <p className="py-8 text-center text-sm text-muted">Loading…</p>
              ) : !jobs.length ? (
                <div className="flex flex-col items-center gap-4 py-10 text-center">
                  <p className="max-w-xs text-sm text-muted">
                    Paste a BookMyShow theatre or seat-map link for the movie you want
                    to book.
                  </p>
                  <button
                    type="button"
                    className="text-sm font-semibold text-primary underline-offset-4 hover:underline"
                    onClick={() => setNewTrackerOpen(true)}
                  >
                    Watch a movie
                  </button>
                </div>
              ) : (
                <div className="flex flex-col gap-8">
                  {groupJobsByTheatre(jobs).map((theatre) => {
                    const trackerCount = theatre.languageGroups.reduce(
                      (n, lg) => n + lg.timeGroups.reduce((m, tg) => m + tg.jobs.length, 0),
                      0
                    );
                    return (
                      <section
                        key={theatre.theatreKey}
                        aria-labelledby={`theatre-${theatre.theatreKey}`}
                      >
                        <h2
                          id={`theatre-${theatre.theatreKey}`}
                          className="mb-4 text-sm font-semibold text-foreground"
                        >
                          {theatre.theatreName}
                          <span className="ml-2 font-normal text-muted">
                            {trackerCount} tracker{trackerCount === 1 ? "" : "s"}
                          </span>
                        </h2>
                        <div className="flex flex-col gap-6 border-l-2 border-border/80 pl-4">
                          {theatre.languageGroups.map((lang) => (
                            <div key={`${theatre.theatreKey}-${lang.languageKey}`}>
                              <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-emerald-400/95">
                                {lang.languageLabel}
                              </h3>
                              <div className="flex flex-col gap-4">
                                {lang.timeGroups.map((timeGroup) => {
                                  const showTimeHeading =
                                    timeGroup.timeLabel !== "—" &&
                                    !/\d+\s+showtime/i.test(timeGroup.timeLabel);
                                  return (
                                  <div
                                    key={`${lang.languageKey}-${timeGroup.timeKey}`}
                                    className="space-y-2"
                                  >
                                    {showTimeHeading ? (
                                      <p className="text-xs font-semibold tabular-nums text-zinc-300">
                                        {timeGroup.timeLabel}
                                      </p>
                                    ) : null}
                                    <ul className="flex flex-col gap-3">
                                      {timeGroup.jobs.map((job) => (
                                        <li key={job.id}>
                                          <JobCard
                                            job={job}
                                            selected={selectedId === job.id}
                                            onSelect={() => setSelectedId(job.id)}
                                            hideLanguageChip
                                            hideTimeChip={showTimeHeading}
                                          />
                                        </li>
                                      ))}
                                    </ul>
                                  </div>
                                  );
                                })}
                              </div>
                            </div>
                          ))}
                        </div>
                      </section>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </main>
      </div>

      {selectedId ? (
        <JobDetailDialog
          jobId={selectedId}
          open
          onOpenChange={(open) => {
            if (!open) setSelectedId(null);
          }}
        />
      ) : null}
    </div>
  );
}
