import type { SeatSection } from "@/types/job";
import { cn } from "@/lib/utils";

export function SectionPicker({
  sections,
  selectedKeys,
  onChange,
}: {
  sections: SeatSection[];
  selectedKeys: Set<string>;
  onChange: (keys: Set<string>) => void;
}) {
  const toggle = (key: string) => {
    const next = new Set(selectedKeys);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    onChange(next);
  };

  if (!sections.length) {
    return <p className="text-sm text-muted">No price sections returned for this show.</p>;
  }

  return (
    <ul className="max-h-64 space-y-2 overflow-y-auto rounded-xl ring-1 ring-border p-2">
      {sections.map((sec) => {
        const key = sec.monitor_key;
        const checked = selectedKeys.has(key);
        return (
          <li key={key}>
            <label
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-lg px-3 py-2 transition-colors",
                checked ? "bg-primary/10 ring-1 ring-primary/30" : "hover:bg-zinc-800/60"
              )}
            >
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 rounded border-border"
                checked={checked}
                onChange={() => toggle(key)}
              />
              <span className="min-w-0 flex-1">
                <span className="font-medium text-foreground">{sec.name}</span>
                <span className="mt-0.5 block text-xs text-muted">
                  {[sec.price_label, sec.status_label].filter(Boolean).join(" · ") ||
                    key}
                </span>
              </span>
            </label>
          </li>
        );
      })}
    </ul>
  );
}
