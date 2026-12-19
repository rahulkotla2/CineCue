import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

type Tone = "run" | "wait" | "err" | "off" | "ok";

const styles: Record<Tone, string> = {
  run: "bg-emerald-500/15 text-emerald-400 ring-emerald-500/25",
  wait: "bg-violet-500/15 text-violet-300 ring-violet-500/25",
  err: "bg-red-500/15 text-red-400 ring-red-500/25",
  off: "bg-zinc-500/15 text-zinc-400 ring-zinc-500/20",
  ok: "bg-sky-500/15 text-sky-400 ring-sky-500/25",
};

export function Badge({
  tone,
  children,
  className,
}: {
  tone: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset",
        styles[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
