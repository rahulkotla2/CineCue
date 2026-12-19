import { useEffect, useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { api } from "@/api/client";
import { formatBmsDateCode, formatPollInterval } from "@/lib/datetime";
import { isSeatLayoutJob, isSeatLayoutUrl } from "@/lib/trackerKind";
import type { CreateJobBody, Job, SeatSection } from "@/types/job";
import { SectionPicker } from "./SectionPicker";
import { ShowtimeGrid } from "./ShowtimeGrid";
import { Button } from "./ui/button";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "./ui/dialog";
import { Input, Select } from "./ui/input";
import { Label } from "./ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/tabs";

type Step = "form" | "confirm";
type TrackerTab = "venue" | "seat_layout";

function discoverySections(job: Job | null): SeatSection[] {
  if (!job) return [];
  if (job.discovered_sections?.length) return job.discovered_sections;
  if (job.discovery?.sections?.length) return job.discovery.sections;
  const lr = job.last_result;
  if (lr?.phase === "discovery" && lr.sections?.length) return lr.sections;
  return [];
}

function urlMatchesTab(tab: TrackerTab, url: string): string | null {
  const trimmed = url.trim();
  if (!trimmed) return "Paste a BookMyShow URL";
  const seat = isSeatLayoutUrl(trimmed);
  if (tab === "venue" && seat) {
    return "This is a seat-layout link. Switch to the Seat releases tab.";
  }
  if (tab === "seat_layout" && !seat) {
    return "Paste a seat-layout URL (movies/…/seat-layout/… from the booking page).";
  }
  return null;
}

export function NewTrackerDialog({
  open,
  onOpenChange,
  onScheduled,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onScheduled: (jobId: string) => void;
}) {
  const [step, setStep] = useState<Step>("form");
  const [trackerTab, setTrackerTab] = useState<TrackerTab>("venue");
  const [venueUrl, setVenueUrl] = useState("");
  const [seatUrl, setSeatUrl] = useState("");
  const [interval, setInterval] = useState(300);
  const [movieScope, setMovieScope] = useState("");
  const [sectionKeys, setSectionKeys] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Job | null>(null);

  const qc = useQueryClient();
  const activeUrl = trackerTab === "venue" ? venueUrl : seatUrl;
  const seatMode = pending ? isSeatLayoutJob(pending) : trackerTab === "seat_layout";

  const reset = () => {
    setStep("form");
    setTrackerTab("venue");
    setVenueUrl("");
    setSeatUrl("");
    setInterval(300);
    setMovieScope("");
    setSectionKeys(new Set());
    setError(null);
    setPending(null);
  };

  useEffect(() => {
    if (!open) reset();
  }, [open]);

  const analyze = useMutation({
    mutationFn: () => {
      const url = activeUrl.trim();
      const mismatch = urlMatchesTab(trackerTab, url);
      if (mismatch) throw new Error(mismatch);
      return api.createJob({ url, interval_seconds: interval } satisfies CreateJobBody);
    },
    onSuccess: (job) => {
      setError(null);
      setPending(job);
      setMovieScope("");
      setSectionKeys(new Set());
      setTrackerTab(isSeatLayoutJob(job) ? "seat_layout" : "venue");
      setStep("confirm");
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  const schedule = useMutation({
    mutationFn: (payload: {
      id: string;
      movie_title_contains: string;
      section_monitor_keys: string[];
    }) =>
      api.scheduleJob(payload.id, {
        movie_title_contains: payload.movie_title_contains,
        section_monitor_keys: payload.section_monitor_keys,
      }),
    onSuccess: (job) => {
      onOpenChange(false);
      qc.invalidateQueries({ queryKey: ["jobs"] });
      onScheduled(job.id);
    },
    onError: (e: Error) => setError(e.message),
  });

  const discoveryShows =
    pending?.discovery?.shows ??
    (pending?.last_result && "shows" in pending.last_result
      ? pending.last_result.shows
      : []) ??
    [];

  const discoveredMovies = pending?.discovered_movies ?? [];
  const sections = useMemo(() => discoverySections(pending), [pending]);

  useEffect(() => {
    if (step !== "confirm" || discoveredMovies.length !== 1) return;
    setMovieScope((prev) => (prev ? prev : discoveredMovies[0]));
  }, [step, discoveredMovies]);

  const previewShows = useMemo(() => {
    if (!movieScope.trim()) return discoveryShows;
    const needle = movieScope.toLowerCase();
    return discoveryShows.filter((s) =>
      (s.movie_title ?? "").toLowerCase().includes(needle)
    );
  }, [discoveryShows, movieScope]);

  const showContext =
    pending?.discovery?.show_context ??
    (pending?.last_result?.phase === "discovery"
      ? pending.last_result.show_context
      : undefined);

  const analyzeLabel =
    trackerTab === "seat_layout" ? "Load sections" : "Load showtimes";

  const goBackToForm = () => {
    if (pending) {
      setTrackerTab(isSeatLayoutJob(pending) ? "seat_layout" : "venue");
    }
    setStep("form");
    setPending(null);
    setError(null);
  };

  return (
    <>
      <Button variant="primary" onClick={() => onOpenChange(true)}>
        <Plus className="h-4 w-4" aria-hidden />
        Watch a movie
      </Button>

      <Dialog open={open} onOpenChange={onOpenChange}>
        <DialogContent
          className={step === "confirm" ? "sm:max-w-[680px]" : "sm:max-w-lg"}
        >
          {step === "form" ? (
            <>
              <DialogHeader>
                <DialogTitle>Watch a movie</DialogTitle>
                <DialogDescription>
                  Paste a BookMyShow link. We ping you when you can book — new times or
                  freed seats.
                </DialogDescription>
              </DialogHeader>
              <DialogBody>
                <Tabs
                  value={trackerTab}
                  onValueChange={(v) => {
                    setTrackerTab(v as TrackerTab);
                    setError(null);
                  }}
                >
                  <TabsList className="mb-1">
                    <TabsTrigger value="venue">New showtimes</TabsTrigger>
                    <TabsTrigger value="seat_layout">Seat releases</TabsTrigger>
                  </TabsList>

                  <TabsContent value="venue" className="space-y-3">
                    <p className="text-sm text-muted">
                      Theatre + date. Telegram when a{" "}
                      <span className="text-foreground">new showtime</span> appears so
                      you can book.
                    </p>
                    <div className="space-y-2">
                      <Label htmlFor="venue-url">Venue URL</Label>
                      <Input
                        id="venue-url"
                        type="url"
                        placeholder="https://in.bookmyshow.com/cinemas/…/buytickets/…"
                        value={venueUrl}
                        onChange={(e) => setVenueUrl(e.target.value)}
                      />
                    </div>
                  </TabsContent>

                  <TabsContent value="seat_layout" className="space-y-3">
                    <p className="text-sm text-muted">
                      One show’s seat map. We alert when{" "}
                      <span className="text-foreground">seats come back</span>{" "}
                      (cancellations) so you can grab them.
                    </p>
                    <div className="space-y-2">
                      <Label htmlFor="seat-url">Seat-layout URL</Label>
                      <Input
                        id="seat-url"
                        type="url"
                        placeholder="https://in.bookmyshow.com/movies/…/seat-layout/…"
                        value={seatUrl}
                        onChange={(e) => setSeatUrl(e.target.value)}
                      />
                    </div>
                  </TabsContent>
                </Tabs>

                <form
                  id="new-tracker-form"
                  className="mt-4 space-y-4 border-t border-border pt-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    analyze.mutate();
                  }}
                >
                  <div className="space-y-2">
                    <Label htmlFor="interval">Check interval (seconds)</Label>
                    <Input
                      id="interval"
                      type="number"
                      min={60}
                      max={86400}
                      value={interval}
                      onChange={(e) =>
                        setInterval(parseInt(e.target.value, 10) || 300)
                      }
                    />
                    <p className="text-xs text-muted">{formatPollInterval(interval)}</p>
                  </div>
                </form>

                {error ? (
                  <p className="mt-4 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/25">
                    {error}
                  </p>
                ) : null}
              </DialogBody>
              <DialogFooter>
                <Button variant="ghost" onClick={() => onOpenChange(false)}>
                  Cancel
                </Button>
                <Button
                  variant="primary"
                  type="submit"
                  form="new-tracker-form"
                  disabled={analyze.isPending || !activeUrl.trim()}
                >
                  {analyze.isPending ? "Loading…" : analyzeLabel}
                </Button>
              </DialogFooter>
            </>
          ) : pending?.can_schedule ? (
            seatMode ? (
              <>
                <DialogHeader>
                  <DialogTitle>Seat releases · choose sections</DialogTitle>
                  <DialogDescription>
                    Baseline current availability, then Telegram when new seats appear in
                    your selection.
                  </DialogDescription>
                </DialogHeader>
                <DialogBody>
                  <div className="mb-4 space-y-1 text-sm">
                    {showContext?.event_title ? (
                      <p className="font-semibold text-foreground">
                        {showContext.event_title}
                      </p>
                    ) : null}
                    <p className="text-muted">
                      {sections.length} price section
                      {sections.length === 1 ? "" : "s"}
                      {(() => {
                        const dates = pending.config?.dates as string[] | undefined;
                        return dates?.[0] ? ` · ${formatBmsDateCode(dates[0])}` : "";
                      })()}
                      {showContext?.show_time ? ` · ${showContext.show_time}` : ""}
                    </p>
                  </div>
                  <div className="space-y-2">
                    <Label>Sections to monitor</Label>
                    <SectionPicker
                      sections={sections}
                      selectedKeys={sectionKeys}
                      onChange={setSectionKeys}
                    />
                  </div>
                  {error ? (
                    <p className="mt-4 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/25">
                      {error}
                    </p>
                  ) : null}
                </DialogBody>
                <DialogFooter>
                  <Button
                    variant="ghost"
                    disabled={schedule.isPending}
                    onClick={goBackToForm}
                  >
                    Back
                  </Button>
                  <Button
                    variant="primary"
                    disabled={schedule.isPending || sectionKeys.size === 0}
                    onClick={() =>
                      schedule.mutate({
                        id: pending.id,
                        movie_title_contains: "",
                        section_monitor_keys: [...sectionKeys],
                      })
                    }
                  >
                    {schedule.isPending ? "Starting…" : "Start monitoring"}
                  </Button>
                </DialogFooter>
              </>
            ) : (
              <>
                <DialogHeader>
                  <DialogTitle>New showtimes · confirm</DialogTitle>
                  <DialogDescription>
                    Baseline these slots, then Telegram only when new showtimes appear.
                  </DialogDescription>
                </DialogHeader>
                <DialogBody>
                  <div className="mb-4 flex flex-wrap gap-4 text-sm">
                    <span>
                      <strong className="text-foreground">{discoveryShows.length}</strong>{" "}
                      showtime{discoveryShows.length === 1 ? "" : "s"}
                    </span>
                    {(() => {
                      const dates = pending.config?.dates as string[] | undefined;
                      return dates?.[0] ? (
                        <span className="text-muted">{formatBmsDateCode(dates[0])}</span>
                      ) : null;
                    })()}
                  </div>
                  <div className="mb-4 space-y-2">
                    <Label htmlFor="movie-scope">Alert for</Label>
                    <Select
                      id="movie-scope"
                      value={movieScope}
                      onChange={(e) => setMovieScope(e.target.value)}
                    >
                      <option value="">All movies at this theatre</option>
                      {discoveredMovies.map((title) => (
                        <option key={title} value={title}>
                          {title}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <ShowtimeGrid
                    shows={previewShows.length ? previewShows : discoveryShows}
                    addedKeys={new Set()}
                    movies={discoveredMovies}
                    compact
                  />
                  {error ? (
                    <p className="mt-4 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-400 ring-1 ring-red-500/25">
                      {error}
                    </p>
                  ) : null}
                </DialogBody>
                <DialogFooter>
                  <Button
                    variant="ghost"
                    disabled={schedule.isPending}
                    onClick={goBackToForm}
                  >
                    Back
                  </Button>
                  <Button
                    variant="primary"
                    disabled={schedule.isPending}
                    onClick={() =>
                      schedule.mutate({
                        id: pending.id,
                        movie_title_contains: movieScope.trim(),
                        section_monitor_keys: [],
                      })
                    }
                  >
                    {schedule.isPending ? "Starting…" : "Start monitoring"}
                  </Button>
                </DialogFooter>
              </>
            )
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}