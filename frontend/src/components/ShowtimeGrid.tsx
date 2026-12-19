import type { ShowRecord } from "@/types/job";
import { formatBmsDateCode, formatBmsShowDateTime, formatRelative } from "@/lib/datetime";
import { availabilityLabel } from "@/lib/labels";
import { groupByMovie } from "@/lib/showtimes";
import { cn } from "@/lib/utils";

function MovieShowtimeBlock({
  title,
  slots,
  addedKeys,
  variant,
}: {
  title: string;
  slots: ShowRecord[];
  addedKeys: Set<string>;
  variant: "new" | "baseline" | "all";
}) {
  return (
    <article className="overflow-hidden rounded-xl ring-1 ring-border">
      <header className="border-b border-border bg-zinc-900/80 px-4 py-3">
        <h4 className="text-sm font-semibold text-foreground">{title}</h4>
        <p className="text-xs text-muted">
          {slots.length} showtime{slots.length === 1 ? "" : "s"}
        </p>
      </header>
      <ul className="divide-y divide-border">
        {slots.map((s) => {
          const isNew = addedKeys.has(s.show_key);
          return (
            <li
              key={s.show_key}
              className={cn(
                "flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between",
                isNew && variant !== "baseline" && "bg-emerald-500/10",
                variant === "baseline" && "bg-zinc-900/30"
              )}
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-base font-semibold tabular-nums text-foreground">
                    {s.show_time_label}
                  </span>
                  {isNew ? (
                    <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-400">
                      New
                    </span>
                  ) : variant === "baseline" ? (
                    <span className="rounded-full bg-zinc-700/50 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-muted">
                      Baseline
                    </span>
                  ) : null}
                </div>
                <p className="mt-0.5 text-xs text-muted">
                  {s.show_date_time
                    ? formatBmsShowDateTime(s.show_date_time)
                    : s.date_code
                      ? formatBmsDateCode(s.date_code)
                      : "—"}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {[s.language, s.format, s.screen_name].filter(Boolean).join(" · ") || "—"}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 text-xs font-medium",
                    s.avail_status === 3 && "bg-emerald-500/15 text-emerald-400",
                    s.avail_status === 0 && "bg-red-500/15 text-red-400",
                    s.avail_status !== 3 &&
                      s.avail_status !== 0 &&
                      "bg-zinc-800 text-muted"
                  )}
                >
                  {availabilityLabel(s.avail_status)}
                </span>
                <a
                  className="text-sm font-semibold text-primary hover:underline"
                  href={s.movie_booking_url || s.booking_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Book
                </a>
              </div>
            </li>
          );
        })}
      </ul>
    </article>
  );
}

function renderByMovies(
  shows: ShowRecord[],
  movies: string[],
  addedKeys: Set<string>,
  variant: "new" | "baseline" | "all"
) {
  const grouped = groupByMovie(shows);
  const order = movies.length ? movies : [...grouped.keys()];
  return (
    <div className="space-y-4">
      {order.map((title) => {
        const slots = grouped.get(title);
        if (!slots?.length) return null;
        return (
          <MovieShowtimeBlock
            key={`${variant}-${title}`}
            title={title}
            slots={slots}
            addedKeys={addedKeys}
            variant={variant}
          />
        );
      })}
    </div>
  );
}

/** Full tracker view: date header, new slots, baseline/current sections. */
export function ShowtimesBoard({
  shows,
  addedKeys,
  baselineKeys,
  movies,
  showDateCode,
  lastFetchedAt,
  baselineEstablished,
}: {
  shows: ShowRecord[];
  addedKeys: Set<string>;
  baselineKeys: Set<string>;
  movies: string[];
  showDateCode: string | null;
  lastFetchedAt: string | null;
  baselineEstablished: boolean;
}) {
  if (!shows.length) {
    return (
      <div className="rounded-xl bg-zinc-900/50 px-4 py-8 text-center ring-1 ring-border">
        <p className="text-sm font-medium text-foreground">No showtimes loaded</p>
        <p className="mt-1 text-xs text-muted">
          Run <strong className="text-foreground">Check now</strong> or wait for the next poll. If
          checks fail, complete browser warmup on the server.
        </p>
      </div>
    );
  }

  const newShows = shows.filter((s) => addedKeys.has(s.show_key));
  const baselineShows = shows.filter((s) => baselineKeys.has(s.show_key));

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 rounded-xl bg-zinc-900/60 px-4 py-3 ring-1 ring-border sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
            Show date
          </p>
          <p className="text-sm font-semibold text-foreground">
            {showDateCode ? formatBmsDateCode(showDateCode) : "—"}
          </p>
        </div>
        <div className="text-left sm:text-right">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
            Last fetch
          </p>
          <p className="text-sm text-muted">
            {lastFetchedAt ? formatRelative(lastFetchedAt) : "From discovery"}
          </p>
          {baselineEstablished ? (
            <p className="text-xs text-muted-foreground">Baseline active — alerts on new slots only</p>
          ) : null}
        </div>
      </div>

      {newShows.length > 0 ? (
        <section>
          <h3 className="mb-3 text-sm font-semibold text-emerald-400">
            New slots ({newShows.length})
          </h3>
          {renderByMovies(newShows, movies, addedKeys, "new")}
        </section>
      ) : null}

      <section>
        <h3 className="mb-1 text-sm font-semibold text-foreground">
          Current showtimes ({baselineShows.length || shows.length})
        </h3>
        <p className="mb-3 text-xs text-muted">
          {baselineEstablished
            ? "These are the showtimes we already knew (your baseline) plus any unchanged slots from the latest scrape."
            : "Everything we saw on the last load — this becomes your baseline when monitoring starts."}
        </p>
        {renderByMovies(
          baselineShows.length ? baselineShows : shows,
          movies,
          addedKeys,
          baselineShows.length ? "baseline" : "all"
        )}
      </section>
    </div>
  );
}

export function ShowtimeGrid({
  shows,
  addedKeys,
  movies,
  compact,
}: {
  shows: ShowRecord[];
  addedKeys: Set<string>;
  movies: string[];
  compact?: boolean;
}) {
  if (compact) {
    return renderByMovies(shows, movies, addedKeys, "all");
  }

  return (
    <ShowtimesBoard
      shows={shows}
      addedKeys={addedKeys}
      baselineKeys={
        new Set(shows.filter((s) => !addedKeys.has(s.show_key)).map((s) => s.show_key))
      }
      movies={movies}
      showDateCode={shows[0]?.date_code ?? null}
      lastFetchedAt={null}
      baselineEstablished={false}
    />
  );
}
