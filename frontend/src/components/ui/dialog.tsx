import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

export const Dialog = DialogPrimitive.Root;
export const DialogTrigger = DialogPrimitive.Trigger;
export const DialogClose = DialogPrimitive.Close;
export const DialogPortal = DialogPrimitive.Portal;

export function DialogOverlay({
  className,
  ...props
}: DialogPrimitive.DialogOverlayProps) {
  return (
    <DialogPrimitive.Overlay
      className={cn(
        "fixed inset-0 z-50 bg-black/75 backdrop-blur-md",
        "data-[state=open]:animate-overlay-in data-[state=closed]:animate-overlay-out",
        className
      )}
      {...props}
    />
  );
}

export function DialogContent({
  className,
  children,
  showClose = true,
  ...props
}: DialogPrimitive.DialogContentProps & { showClose?: boolean }) {
  return (
    <DialogPortal>
      <DialogOverlay />
      <DialogPrimitive.Content
        className={cn(
          "fixed z-50 flex max-h-[92dvh] flex-col overflow-hidden border border-border bg-card shadow-2xl shadow-black/60",
          "focus:outline-none",
          /* Mobile: bottom sheet */
          "inset-x-0 bottom-0 top-auto w-full rounded-t-2xl rounded-b-none border-b-0",
          "pb-[env(safe-area-inset-bottom,0px)]",
          "data-[state=open]:animate-sheet-in data-[state=closed]:animate-sheet-out",
          /* Desktop: centered modal */
          "sm:inset-x-auto sm:bottom-auto sm:left-1/2 sm:top-1/2 sm:w-[min(calc(100vw-2rem),720px)] sm:max-h-[min(90dvh,880px)] sm:rounded-2xl sm:border-b",
          "sm:data-[state=open]:animate-dialog-in sm:data-[state=closed]:animate-dialog-out",
          className
        )}
        {...props}
      >
        {/* Drag handle hint on mobile */}
        <div
          className="mx-auto mt-2.5 mb-0.5 h-1 w-11 shrink-0 rounded-full bg-zinc-600/90 sm:hidden"
          aria-hidden
        />
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">{children}</div>
        {showClose ? (
          <DialogPrimitive.Close
            className="absolute right-3 top-3 rounded-lg p-2.5 text-muted transition-colors hover:bg-zinc-800 hover:text-foreground focus:outline-none focus:ring-2 focus:ring-primary/40 sm:right-4 sm:top-4"
            aria-label="Close"
          >
            <X className="h-5 w-5 sm:h-4 sm:w-4" />
          </DialogPrimitive.Close>
        ) : null}
      </DialogPrimitive.Content>
    </DialogPortal>
  );
}

export function DialogHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex shrink-0 flex-col gap-2 border-b border-border px-4 py-4 pr-12 sm:px-6 sm:py-5 sm:pr-14",
        className
      )}
      {...props}
    />
  );
}

export function DialogTitle({
  className,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Title>) {
  return (
    <DialogPrimitive.Title
      className={cn("text-lg font-semibold tracking-tight text-foreground", className)}
      {...props}
    />
  );
}

export function DialogDescription({
  className,
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Description>) {
  return (
    <DialogPrimitive.Description
      className={cn("text-sm leading-relaxed text-muted", className)}
      {...props}
    />
  );
}

export function DialogBody({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-3 modal-scroll sm:px-6 sm:py-5",
        className
      )}
      {...props}
    />
  );
}

export function DialogFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex shrink-0 flex-col gap-2 border-t border-border px-4 py-3 sm:flex-row sm:justify-end sm:px-6 sm:py-4",
        "[&>button]:w-full sm:[&>button]:w-auto",
        className
      )}
      {...props}
    />
  );
}
