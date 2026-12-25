interface BannerProps {
  tone: "error" | "warning" | "success" | "info";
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
      className={`flex items-start justify-between gap-3 rounded border px-4 py-2.5 text-sm ${styles}`}
    >
      <span>{message}</span>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full hover:opacity-75 cursor-pointer"
        >
          <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
            close
          </span>
        </button>
      )}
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
