import { Dialog, DialogBody, DialogContent } from "./ui/dialog";
import { JobDetailPanel } from "./JobDetailPanel";
import { isSeatLayoutJob } from "@/lib/trackerKind";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";

export function JobDetailDialog({
  jobId,
  open,
  onOpenChange,
}: {
  jobId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const jobQuery = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.getJob(jobId),
    enabled: open,
  });
  const wide = jobQuery.data ? isSeatLayoutJob(jobQuery.data) : false;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className={wide ? "sm:max-w-[780px]" : "sm:max-w-[720px]"}
        showClose
      >
        <DialogBody className="pb-2 pt-1 sm:pt-4">
          <JobDetailPanel jobId={jobId} onClose={() => onOpenChange(false)} />
        </DialogBody>
      </DialogContent>
    </Dialog>
  );
}
