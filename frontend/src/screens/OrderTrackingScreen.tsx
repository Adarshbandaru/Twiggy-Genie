import { useState } from "react";
import { AnimatedCheck } from "../components/UiPrimitives";
import { formatInr, type OrderView } from "../types";

const LIFECYCLE_STAGES = [
  { key: "PLACED", label: "Order placed" },
  { key: "ACCEPTED", label: "Accepted by kitchen" },
  { key: "PREPARING", label: "Preparing your meal" },
  { key: "OUT_FOR_DELIVERY", label: "Out for delivery" },
  { key: "DELIVERED", label: "Delivered" },
];

interface OrderTrackingScreenProps {
  order: OrderView | null;
  refreshing: boolean;
  cancelling: boolean;
  onRefresh: () => void;
  onCancelOrder: () => void;
  onStartNewRequest: () => void;
}

export function OrderTrackingScreen({
  order,
  refreshing,
  cancelling,
  onRefresh,
  onCancelOrder,
  onStartNewRequest,
}: OrderTrackingScreenProps) {
  const [confirmOpen, setConfirmOpen] = useState(false);

  if (!order) {
    return (
      <main className="editorial-container py-14">
        <div className="mx-auto max-w-md rounded border border-outline-variant bg-surface-container-low p-8 text-center space-y-4">
          <h1 className="font-headline text-3xl font-medium text-on-surface">No active order</h1>
          <p className="text-sm text-on-surface-variant">
            Once an order is confirmed by the backend, live status transitions and ETA appear here.
          </p>
          <button
            type="button"
            onClick={onStartNewRequest}
            className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
          >
            Start new Genie request
          </button>
        </div>
      </main>
    );
  }

  const canCancel = order.status === "PLACED" || order.status === "ACCEPTED";
  const isCancelled = order.status === "CANCELLED";
  const currentIdx = LIFECYCLE_STAGES.findIndex((s) => s.key === order.status);

  return (
    <main className="editorial-container py-8">
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <section className="space-y-6 lg:col-span-8">
          <header className="space-y-2 border-b border-outline-variant pb-4">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-0.5 font-mono text-xs font-medium ${
                  isCancelled
                    ? "bg-error-container text-on-error-container"
                    : "bg-success-container text-on-success-container"
                }`}
              >
                <span
                  className={`inline-block h-2 w-2 rounded-full ${
                    isCancelled ? "bg-error" : order.status === "DELIVERED" ? "bg-success" : "bg-success tg-pulse-dot"
                  }`}
                  aria-hidden="true"
                />
                {order.status}
              </span>
              <span className="font-mono text-xs text-on-surface-variant">
                ID: {order.order_id.slice(0, 8)}…
              </span>
            </div>
            <h1 className="font-display text-4xl font-medium text-on-surface">
              {isCancelled
                ? `Order cancelled at ${order.restaurant_name}`
                : `${order.restaurant_name} · ${order.eta_minutes} min ETA`}
            </h1>
          </header>

          {/* Vertical order status timeline */}
          <div className="tg-card rounded-md border border-outline-variant bg-surface-container-lowest p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-2xl font-medium text-on-surface">
                Order status timeline
              </h2>
              <button
                type="button"
                disabled={refreshing}
                onClick={onRefresh}
                className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container disabled:opacity-50 cursor-pointer"
              >
                {refreshing ? "Refreshing..." : "Refresh status"}
              </button>
            </div>

            <ol className="space-y-4">
              {LIFECYCLE_STAGES.map((stage, idx) => {
                const reached = !isCancelled && currentIdx >= idx;
                const transition = order.transitions.find((t) => t.to_status === stage.key);
                return (
                  <li key={stage.key} className="flex items-start gap-3">
                    <span
                      className={`mt-1 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[11px] font-bold ${
                        reached
                          ? "border-success bg-success text-on-success"
                          : "border-outline-variant bg-surface-container-low text-on-surface-variant"
                      }`}
                    >
                      {reached ? <AnimatedCheck /> : idx + 1}
                    </span>
                    <div className="flex-1">
                      <p className={`text-sm font-bold ${reached ? "text-on-surface" : "text-on-surface-variant"}`}>
                        {stage.label}
                      </p>
                      {transition && (
                        <p className="font-mono text-xs text-on-surface-variant">
                          {new Date(transition.occurred_at).toLocaleTimeString()}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
              {isCancelled && (
                <li className="flex items-start gap-3">
                  <span className="mt-1 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-error text-[11px] font-bold text-on-error">
                    ×
                  </span>
                  <div>
                    <p className="text-sm font-bold text-error">Order cancelled</p>
                  </div>
                </li>
              )}
            </ol>
          </div>
        </section>

        {/* Order receipt aside */}
        <aside className="lg:col-span-4">
          <div className="sticky top-24 rounded border border-outline-variant bg-surface-container-low p-6 space-y-4">
            <h2 className="font-headline text-2xl font-medium text-on-surface">Order receipt</h2>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between text-on-surface-variant">
                <dt>Restaurant</dt>
                <dd className="font-bold text-on-surface">{order.restaurant_name}</dd>
              </div>
              <div className="flex justify-between text-on-surface-variant">
                <dt>Status</dt>
                <dd className="font-mono text-xs text-on-surface">{order.status}</dd>
              </div>
              <div className="flex justify-between border-t border-outline-variant pt-3 text-base font-bold text-on-surface">
                <dt>Total paid</dt>
                <dd className="font-mono tabular-nums">{formatInr(order.total_amount)}</dd>
              </div>
            </dl>

            <div className="space-y-2 pt-2">
              <button
                type="button"
                onClick={onStartNewRequest}
                className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
              >
                Start new Genie request
              </button>

              {canCancel ? (
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={() => setConfirmOpen(true)}
                  className="w-full rounded-full border border-error bg-surface-container-lowest py-2.5 text-sm font-bold text-error hover:bg-error-container disabled:opacity-50 cursor-pointer"
                >
                  {cancelling ? "Cancelling..." : "Cancel order"}
                </button>
              ) : (
                !isCancelled && (
                  <p className="text-xs text-on-surface-variant">
                    Cancellation is allowed only in <span className="font-mono">PLACED</span> or{" "}
                    <span className="font-mono">ACCEPTED</span> status.
                  </p>
                )
              )}
            </div>
          </div>
        </aside>
      </div>

      {/* Accessible cancellation confirmation modal */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="cancel-dialog-title"
            className="w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest p-6 space-y-4"
          >
            <h2 id="cancel-dialog-title" className="font-headline text-2xl font-medium text-on-surface">
              Cancel order #{order.order_id.slice(0, 8)}?
            </h2>
            <p className="text-sm text-on-surface-variant">
              The kitchen has not entered preparation yet. This action cannot be undone.
            </p>
            <div className="flex justify-end gap-2 pt-2 border-t border-outline-variant">
              <button
                type="button"
                onClick={() => setConfirmOpen(false)}
                className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Keep order
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirmOpen(false);
                  onCancelOrder();
                }}
                className="rounded-full bg-error px-4 py-2 text-sm font-bold text-on-error hover:opacity-90 cursor-pointer"
              >
                Confirm cancellation
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
