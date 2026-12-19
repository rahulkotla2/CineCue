import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { api } from "@/api/client";
import type { Job } from "@/types/job";
import { formatRelativeWithAbsolute } from "@/lib/datetime";
import { jobListDisplay } from "@/lib/jobListMeta";
import { extractShowtimes, summarizeLastResult } from "@/lib/showtimes";
import { summarizeSeatLastResult } from "@/lib/seatMonitor";
import { isSeatLayoutJob } from "@/lib/trackerKind";
import { cn } from "@/lib/utils";
import { MetaChip } from "./MetaChip";
import { PipelineBar } from "./PipelineBar";
import { StatusBadge } from "./StatusBadge";
import { Button } from "./ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "./ui/dialog";

export function JobCard({
  job,
  selected,
  onSelect,
  hideLanguageChip = false,
  hideTimeChip = false,
}: {
  job: Job;
  selected: boolean;
  onSelect: () => void;
  hideLanguageChip?: boolean;
  hideTimeChip?: boolean;
}) {
  const { shows } = extractShowtimes(job);
  const meta = jobListDisplay(job);
  const summary = isSeatLayoutJob(job)
    ? summarizeSeatLastResult(job.last_result)
    : summarizeLastResult(job.last_result);
  const seat = isSeatLayoutJob(job);
  const sectionCount =
    job.discovered_sections?.length ??
    (Array.isArray(job.config.section_monitor_keys)
      ? job.config.section_monitor_keys.length
      : 0);
  const subtitle = seat
    ? `${sectionCount} section(s) · ${summary}`
    : `${shows.length} showtime${shows.length === 1 ? "" : "s"} · ${summary}`;

  return (
    <button
      type="button"
      className={cn(
        "group w-full rounded-2xl border border-border bg-zinc-900/50 p-4 text-left transition-all duration-200",
        "hover:border-primary/40 hover:bg-zinc-900/80",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50",
        selected && "border-primary/50 ring-1 ring-primary/30"
      )}
      onClick={onSelect}
    >
      <div className="mb-2 flex flex-wrap gap-1.5">
        <MetaChip variant="accent" title="Show date">
          {meta.dateLabel}
        </MetaChip>
        {meta.languageLabel !== "—" && !hideLanguageChip ? (
          <MetaChip title="Language / format">{meta.languageLabel}</MetaChip>
        ) : null}
        {meta.timeLabel !== "—" && !hideTimeChip ? (
          <MetaChip title="Show time">{meta.timeLabel}</MetaChip>
        ) : null}
        <MetaChip variant="muted">{meta.kindLabel}</MetaChip>
      </div>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-semibold text-foreground">{meta.title}</h3>
          <p className="mt-1 text-xs text-muted">{subtitle}</p>
        </div>
        <StatusBadge status={job.status} label={job.status_label} />
      </div>
      <div className="mt-3">
        <PipelineBar status={job.status} />
      </div>
      <div className="mt-3 flex items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>Last check {formatRelativeWithAbsolute(job.last_check_at)}</span>
        <ChevronRight className="h-4 w-4 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-primary" />
      </div>
      {job.last_error ? (
        <p className="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400 ring-1 ring-red-500/20">
          {job.last_error}
        </p>
      ) : null}
    </button>
  );
}

export function JobCardActions({
  job,
  onDeleted,
}: {
  job: Job;
  onDeleted: () => void;
}) {
  const qc = useQueryClient();
  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["jobs"] });
    qc.invalidateQueries({ queryKey: ["job", job.id] });
    qc.invalidateQueries({ queryKey: ["events", job.id] });
  };

  const schedule = useMutation({
    mutationFn: () => api.scheduleJob(job.id),
    onSuccess: invalidate,
  });
  const stop = useMutation({
    mutationFn: () => api.stopJob(job.id),
    onSuccess: invalidate,
  });
  const check = useMutation({
    mutationFn: () => api.checkNow(job.id),
    onSuccess: invalidate,
  });
  const del = useMutation({
    mutationFn: () => api.deleteJob(job.id),
    onSuccess: () => {
      invalidate();
      onDeleted();
    },
  });

  const [deleteOpen, setDeleteOpen] = useState(false);
  const busy =
    schedule.isPending || stop.isPending || check.isPending || del.isPending;

  return (
    <div
      className="grid grid-cols-2 gap-2 sm:grid-cols-3 sm:flex sm:flex-wrap sm:gap-2"
      onClick={(e) => e.stopPropagation()}
    >
      {job.can_schedule ? (
        <Button
          variant="primary"
          className="col-span-2 min-h-10 w-full py-2 sm:col-span-1 sm:w-auto"
          disabled={busy}
          onClick={() => schedule.mutate()}
        >
          {schedule.isPending ? "Starting…" : "Start monitoring"}
        </Button>
      ) : null}
      {job.status === "running" ? (
        <>
          <Button
            variant="secondary"
            className="min-h-10 w-full py-2 sm:w-auto"
            disabled={busy}
            onClick={() => check.mutate()}
          >
            Check now
          </Button>
          <Button
            variant="secondary"
            className="min-h-10 w-full py-2 sm:w-auto"
            disabled={busy}
            onClick={() => stop.mutate()}
          >
            Stop
          </Button>
        </>
      ) : null}
      <Button
        variant="danger"
        className="col-span-2 min-h-10 w-full py-2 sm:col-span-1 sm:w-auto"
        disabled={busy}
        onClick={() => setDeleteOpen(true)}
      >
        Delete
      </Button>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete tracker?</DialogTitle>
            <DialogDescription>
              Removes this tracker and its saved baseline. You can add the same URL again later.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              disabled={del.isPending}
              onClick={() => {
                del.mutate();
                setDeleteOpen(false);
              }}
            >
              {del.isPending ? "Deleting…" : "Delete"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
