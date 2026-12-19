import type { JobNotification } from "@/types/job";
import { formatDateTime } from "@/lib/datetime";
import { cn } from "@/lib/utils";

export function NotificationList({ items }: { items: JobNotification[] }) {
  if (!items.length) {
    return <p className="text-sm text-muted">No Telegram messages sent yet.</p>;
  }

  return (
    <ul className="space-y-2">
      {items.map((n) => (
        <li
          key={n.id}
          className={cn(
            "rounded-xl px-4 py-3 ring-1",
            n.success
              ? "bg-emerald-500/10 ring-emerald-500/20"
              : "bg-red-500/10 ring-red-500/20"
          )}
        >
          <div className="flex items-center justify-between gap-2 text-xs">
            <span
              className={cn(
                "font-bold uppercase tracking-wide",
                n.success ? "text-emerald-400" : "text-red-400"
              )}
            >
              {n.success ? "Sent" : "Failed"}
            </span>
            <time className="text-muted" dateTime={n.created_at}>
              {formatDateTime(n.created_at)}
            </time>
          </div>
          <p className="mt-2 whitespace-pre-wrap text-sm text-foreground">{n.message}</p>
          {n.error ? <p className="mt-1 text-xs text-red-400">{n.error}</p> : null}
        </li>
      ))}
    </ul>
  );
}
