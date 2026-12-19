import type { Job } from "@/types/job";

export function isSeatLayoutJob(job: Job): boolean {
  return (
    job.tracker_type === "seat_layout" ||
    job.config?.adapter === "bookmyshow_seat_layout"
  );
}

export function isSeatLayoutUrl(url: string): boolean {
  return url.includes("/seat-layout/");
}
