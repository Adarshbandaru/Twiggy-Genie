import { useEffect, useId, useState } from "react";
import {
  pushToast,
  shouldAutoDismissToast,
  type ToastItem,
  type ToastTone,
} from "../toastLogic";

export { pushToast, shouldAutoDismissToast, type ToastItem, type ToastTone };

interface BannerProps {
  tone: ToastTone;
  message: string;
  onDismiss?: () => void;
}

export function StatusBanner({ tone, message, onDismiss }: BannerProps) {
  const styles = {
    error: "border-error bg-error-container text-on-error-container",
    warning: "border-warning bg-warning-container text-on-warning-container",
    success: "border-success bg-success-container text-on-success-container",
    info: "border-outline-variant bg-surface-container-low text-on-surface",
  }[tone];

  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`tg-toast-enter flex items-start justify-between gap-3 rounded-md border px-4 py-2.5 text-sm ${styles}`}
    >
      <span>{message}</span>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="tg-btn-press inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full hover:opacity-75 cursor-pointer"
        >
          <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
            close
          </span>
        </button>
      )}
    </div>
  );
}

function ToastCard({ item, onDismiss }: { item: ToastItem; onDismiss: (id: string) => void }) {
  useEffect(() => {
    if (!shouldAutoDismissToast(item.tone)) return;
    const timer = window.setTimeout(() => onDismiss(item.id), 4000);
    return () => window.clearTimeout(timer);
  }, [item.id, item.tone, onDismiss]);

  return (
    <div className="tg-popover">
      <StatusBanner tone={item.tone} message={item.message} onDismiss={() => onDismiss(item.id)} />
    </div>
  );
}

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}) {
  if (!toasts.length) return null;
  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex w-[calc(100vw-2rem)] max-w-sm flex-col gap-2"
    >
      {toasts.map((item) => (
        <ToastCard key={item.id} item={item} onDismiss={onDismiss} />
      ))}
    </div>
  );
}

export function OdometerValue({ value, className = "" }: { value: string | number; className?: string }) {
  const display = String(value);
  return (
    <span key={display} className={`tg-odometer tabular-nums ${className}`}>
      {display}
    </span>
  );
}

export function AnimatedCheck({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <path
        d="M3.2 8.4L6.6 11.8L12.8 4.8"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="tg-check-path"
      />
    </svg>
  );
}

export function CollapsibleSection({
  title,
  children,
  defaultOpen = false,
}: {
  title: string;
  children: React.ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const panelId = useId();
  return (
    <div className="rounded border border-outline-variant bg-surface-container-low">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((v) => !v)}
        className="tg-btn-press flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs font-bold text-on-surface-variant hover:text-on-surface cursor-pointer"
      >
        <span>{title}</span>
        <span
          className={`material-symbols-outlined text-[16px] transition-transform ${open ? "rotate-180" : ""}`}
          aria-hidden="true"
        >
          expand_more
        </span>
      </button>
      <div id={panelId} className="tg-accordion" data-open={open}>
        <div className="tg-accordion-inner">
          <div className="border-t border-outline-variant px-3 py-2">{children}</div>
        </div>
      </div>
    </div>
  );
}

export function DietBadge({ vegType }: { vegType: string }) {
  const isVeg = vegType === "veg" || vegType === "jain";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide ${
        isVeg
          ? "bg-success-container text-on-success-container"
          : "bg-warning-container text-on-warning-container"
      }`}
    >
      {vegType}
    </span>
  );
}

export function CaveatNotice({ caveats }: { caveats: string[] }) {
  if (!caveats.length) return null;
  return (
    <div className="rounded border border-warning bg-warning-container px-3 py-2 text-xs text-on-warning-container">
      <span className="font-bold">Catalog metadata caveat: </span>
      {caveats.join(" · ")}. Confirm ingredients with the restaurant before ordering.
    </div>
  );
}
