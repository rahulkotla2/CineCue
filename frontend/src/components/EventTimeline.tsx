import { useState } from "react";
import type { JobEvent } from "@/types/job";
import { formatDateTime, formatRelative } from "@/lib/datetime";
import { phaseLabel } from "@/lib/labels";
import { cn } from "@/lib/utils";
import { EventDetailView } from "./EventDetailView";
import { Button } from "./ui/button";

const DEFAULT_VISIBLE = 1;

function TimelineItem({
  e,
  showRawDetail,
}: {
  e: JobEvent;
  showRawDetail?: boolean;
}) {
  const isError = e.phase.includes("failed");
  const isSuccess =
    e.phase.includes("completed") || e.phase === "monitoring_started";

  return (
    <div className="relative border-l-2 border-border pl-4 pb-6 last:pb-0">
      <span
        className={cn(
          "absolute -left-[5px] top-1.5 h-2 w-2 rounded-full ring-2 ring-card",
          isError && "bg-red-500",
          isSuccess && !isError && "bg-emerald-500",
          !isError && !isSuccess && "bg-zinc-600"
        )}
        aria-hidden
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold text-primary">{phaseLabel(e.phase)}</span>
        <time className="text-xs text-muted" dateTime={e.created_at}>
          {formatRelative(e.created_at)}
        </time>
      </div>
      <p className="mt-1 text-sm font-medium text-foreground">{e.message}</p>
      <p className="mt-0.5 text-xs text-muted-foreground">{formatDateTime(e.created_at)}</p>
      {showRawDetail && e.detail ? (
        <pre className="mt-2 max-h-28 overflow-auto rounded-lg bg-zinc-950 p-3 font-mono text-[11px] text-muted ring-1 ring-border">
          {JSON.stringify(e.detail, null, 2)}
        </pre>
      ) : (
        <div className="mt-2">
          <EventDetailView event={e} />
        </div>
      )}
    </div>
  );
}

export function EventTimeline({
  events,
  showRawDetail,
  defaultVisible = DEFAULT_VISIBLE,
}: {
  events: JobEvent[];
  showRawDetail?: boolean;
  defaultVisible?: number;
}) {
  const [expanded, setExpanded] = useState(false);

  if (!events.length) {
    return <p className="text-sm text-muted">No activity yet for this tracker.</p>;
  }

  const ordered = [...events].reverse();
  const limit = Math.max(1, defaultVisible);
  const hiddenCount = Math.max(0, ordered.length - limit);
  const visible = expanded || hiddenCount === 0 ? ordered : ordered.slice(0, limit);

  return (
    <div>
      <div className="ml-1">
        {visible.map((e) => (
          <TimelineItem key={e.id} e={e} showRawDetail={showRawDetail} />
        ))}
      </div>
      {hiddenCount > 0 && !expanded ? (
        <Button variant="ghost" className="mt-2 h-9" onClick={() => setExpanded(true)}>
          Show {hiddenCount} earlier
        </Button>
      ) : null}
      {expanded && ordered.length > limit ? (
        <Button variant="ghost" className="mt-2 h-9" onClick={() => setExpanded(false)}>
          Show less
        </Button>
      ) : null}
    </div>
  );
}
