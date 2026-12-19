import { statusTone } from "@/lib/showtimes";
import { Badge } from "@/components/ui/badge";

const labels: Record<string, string> = {
  running: "Monitoring",
  awaiting_schedule: "Ready",
  discovering: "Analyzing",
  warming: "Warm start",
  error: "Error",
  stopped: "Stopped",
};

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const tone = statusTone(status);
  const badgeTone =
    tone === "run" ? "run" : tone === "wait" ? "wait" : tone === "err" ? "err" : "off";
  return (
    <Badge tone={badgeTone}>
      <span
        className={`h-1.5 w-1.5 rounded-full ${badgeTone === "run" ? "bg-emerald-400" : "bg-current opacity-60"}`}
        aria-hidden
      />
      {label ?? labels[status] ?? status}
    </Badge>
  );
}
