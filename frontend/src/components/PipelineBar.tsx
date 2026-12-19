import { pipelineStep } from "@/lib/showtimes";
import { cn } from "@/lib/utils";

const STEPS = ["Analyze", "Confirm", "Warm", "Monitor"];

export function PipelineBar({ status }: { status: string }) {
  const step = pipelineStep(status);
  const failed = status === "error";

  return (
    <div className="flex gap-1" title={status} aria-label="Progress">
      {STEPS.map((name, i) => {
        const done = !failed && i < step;
        const active = !failed && i === step && status !== "stopped";
        const fail = failed && i === Math.min(step, 3);
        return (
          <div key={name} className="flex flex-1 flex-col gap-1">
            <div
              className={cn(
                "h-1 rounded-full transition-colors duration-300",
                fail && "bg-red-500",
                done && "bg-emerald-500",
                active && "bg-primary",
                !done && !active && !fail && "bg-zinc-800"
              )}
            />
          </div>
        );
      })}
    </div>
  );
}
