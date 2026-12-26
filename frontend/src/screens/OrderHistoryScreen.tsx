import { formatInr, type OrderHistoryPage, type OrderView } from "../types";

const ACTIVE_STATUSES = new Set(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]);

interface OrderHistoryScreenProps {
  history: OrderHistoryPage | null;
  loading: boolean;
  loadingMore: boolean;
  error: string;
  detail: OrderView | null;
  loadingDetail: boolean;
  onRefresh: () => void;
  onLoadMore: () => void;
  onOpenDetails: (orderId: string) => void;
  onCloseDetails: () => void;
  onTrack: (orderId: string) => void;
}

function statusLabel(status: string): string {
  if (ACTIVE_STATUSES.has(status)) return "Active";
  if (status === "DELIVERED") return "Delivered";
  if (status === "CANCELLED") return "Cancelled";
  return status;
}

export function OrderHistoryScreen({
  history,
  loading,
  loadingMore,
  error,
  detail,
  loadingDetail,
  onRefresh,
  onLoadMore,
  onOpenDetails,
  onCloseDetails,
  onTrack,
}: OrderHistoryScreenProps) {
  return (
    <main className="editorial-container py-8">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-3 border-b border-outline-variant pb-4">
        <div>
          <p className="font-mono text-xs font-bold uppercase tracking-wider text-accent-text">Your account</p>
          <h1 className="font-display text-4xl font-medium text-on-surface">Order history</h1>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-xs font-bold text-on-surface hover:bg-surface-container disabled:opacity-50 cursor-pointer"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {error && (
        <div role="alert" className="mb-4 rounded border border-error bg-error-container px-4 py-3 text-sm text-on-error-container">
          {error}
        </div>
      )}

      {loading && !history ? (
        <div className="space-y-3" aria-label="Loading order history">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-36 animate-pulse rounded-md border border-outline-variant bg-surface-container-low" />
          ))}
        </div>
      ) : history && history.orders.length === 0 ? (
        <section className="mx-auto max-w-lg rounded-md border border-outline-variant bg-surface-container-lowest p-10 text-center space-y-3">
          <span className="material-symbols-outlined text-5xl text-primary" aria-hidden="true">receipt_long</span>
          <h2 className="font-headline text-2xl font-medium text-on-surface">No orders yet</h2>
          <p className="text-sm text-on-surface-variant">Your confirmed orders will appear here after checkout.</p>
        </section>
      ) : (
        <section className="space-y-3" aria-label="Orders">
          {history?.orders.map((order) => {
            const active = ACTIVE_STATUSES.has(order.status);
            const itemSummary = (order.items ?? []).map((item) => `${item.quantity}× ${item.dish_name}`).join(", ");
            return (
              <article key={order.order_id} className="rounded-md border border-outline-variant bg-surface-container-lowest p-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`rounded-full px-3 py-0.5 font-mono text-xs font-bold ${
                        order.status === "DELIVERED"
                          ? "bg-success-container text-on-success-container"
                          : order.status === "CANCELLED"
                            ? "bg-error-container text-on-error-container"
                            : "bg-primary-container text-on-primary-container"
                      }`}>
                        {statusLabel(order.status)}
                      </span>
                      <span className="font-mono text-xs text-on-surface-variant">
                        #{order.order_id.slice(0, 8)}
                      </span>
                    </div>
                    <h2 className="font-headline text-xl font-medium text-on-surface">{order.restaurant_name}</h2>
                    <p className="text-xs text-on-surface-variant">
                      {order.created_at ? new Date(order.created_at).toLocaleString() : "Order date unavailable"}
                    </p>
                    <p className="max-w-2xl text-sm text-on-surface-variant">{itemSummary || "Item summary unavailable"}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:items-end">
                    <p className="font-mono text-lg font-bold text-on-surface">{formatInr(order.total_amount)}</p>
                    <div className="flex gap-2">
                      {active && (
                        <button
                          type="button"
                          onClick={() => onTrack(order.order_id)}
                          className="rounded-full bg-primary px-4 py-2 text-xs font-bold text-on-primary hover:bg-primary-container cursor-pointer"
                        >
                          Track order
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => onOpenDetails(order.order_id)}
                        className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                      >
                        View details
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
          {history?.pagination.has_more && (
            <button
              type="button"
              onClick={onLoadMore}
              disabled={loadingMore}
              className="mx-auto block rounded-full border border-outline-variant bg-surface-container-low px-5 py-2 text-sm font-bold text-on-surface hover:bg-surface-container disabled:opacity-50 cursor-pointer"
            >
              {loadingMore ? "Loading..." : "Load more"}
            </button>
          )}
        </section>
      )}

      {(detail || loadingDetail) && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-inverse-surface/60 p-0 sm:items-center sm:p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="order-detail-title" className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-t-md border border-outline-variant bg-surface-container-lowest p-5 sm:rounded-md sm:p-6">
            {loadingDetail ? (
              <p className="py-8 text-center text-sm text-on-surface-variant">Loading order details...</p>
            ) : detail ? (
              <div className="space-y-5">
                <header className="flex items-start justify-between gap-3 border-b border-outline-variant pb-4">
                  <div>
                    <p className="font-mono text-xs text-on-surface-variant">#{detail.order_id}</p>
                    <h2 id="order-detail-title" className="font-headline text-2xl font-medium text-on-surface">{detail.restaurant_name}</h2>
                  </div>
                  <button type="button" onClick={onCloseDetails} aria-label="Close order details" className="material-symbols-outlined h-9 w-9 rounded-full text-on-surface hover:bg-surface-container cursor-pointer">close</button>
                </header>
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  <div><dt className="text-on-surface-variant">Status</dt><dd className="font-bold">{statusLabel(detail.status)}</dd></div>
                  <div><dt className="text-on-surface-variant">Placed</dt><dd>{detail.created_at ? new Date(detail.created_at).toLocaleString() : "-"}</dd></div>
                  {detail.eta_minutes > 0 && <div><dt className="text-on-surface-variant">ETA</dt><dd>{detail.eta_minutes} min</dd></div>}
                </dl>
                <section>
                  <h3 className="mb-2 font-headline text-lg font-medium">Items</h3>
                  <div className="space-y-2">
                    {detail.items?.map((item) => (
                      <div key={item.dish_id} className="flex justify-between gap-3 border-b border-outline-variant pb-2 text-sm">
                        <span>{item.quantity}× {item.dish_name}</span>
                        <span className="font-mono font-bold">{formatInr(item.line_total)}</span>
                      </div>
                    ))}
                  </div>
                </section>
                {detail.address && (
                  <section>
                    <h3 className="mb-1 font-headline text-lg font-medium">Delivery address</h3>
                    <p className="text-sm text-on-surface-variant">{detail.address.label}: {detail.address.address_line}, {detail.address.city}</p>
                  </section>
                )}
                <dl className="space-y-1 border-t border-outline-variant pt-3 text-sm">
                  <div className="flex justify-between"><dt>Subtotal</dt><dd>{formatInr(detail.subtotal ?? "0")}</dd></div>
                  <div className="flex justify-between"><dt>Delivery fee</dt><dd>{formatInr(detail.delivery_fee ?? "0")}</dd></div>
                  <div className="flex justify-between"><dt>Platform fee</dt><dd>{formatInr(detail.platform_fee ?? "0")}</dd></div>
                  <div className="flex justify-between"><dt>Tax</dt><dd>{formatInr(detail.tax_amount ?? "0")}</dd></div>
                  <div className="flex justify-between border-t border-outline-variant pt-2 font-bold"><dt>Total</dt><dd>{formatInr(detail.total_amount)}</dd></div>
                </dl>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </main>
  );
}
