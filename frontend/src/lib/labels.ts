export function phaseLabel(phase: string): string {
  const map: Record<string, string> = {
    discover_started: "Discovery started",
    discover_completed: "Discovery complete",
    discover_failed: "Discovery failed",
    warm_started: "Warm start",
    warm_completed: "Warm start complete",
    warm_failed: "Warm start failed",
    monitoring_started: "Monitoring active",
    check_completed: "Poll completed",
    check_failed: "Poll failed",
  };
  return map[phase] ?? phase.replace(/_/g, " ");
}

export function availabilityLabel(code: number): string {
  if (code === 3) return "Available";
  if (code === 0) return "Unavailable";
  if (code === 1) return "Fast filling";
  if (code === 2) return "Almost full";
  return code ? `Code ${code}` : "Unknown";
}
