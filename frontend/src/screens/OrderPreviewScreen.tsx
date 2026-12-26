import { CaveatNotice } from "../components/UiPrimitives";
import { formatInr, type CartView, type OrderPreview } from "../types";

interface OrderPreviewScreenProps {
  preview: OrderPreview | null;
  cart: CartView | null;
  placing: boolean;
  onEditCart: () => void;
  onPlaceStandardOrder: () => void;
  onProceedToHighValueApproval: () => void;
}

export function OrderPreviewScreen({
  preview,
  cart,
  placing,
  onEditCart,
  onPlaceStandardOrder,
  onProceedToHighValueApproval,
}: OrderPreviewScreenProps) {
  if (!preview) {
    return (
      <main className="editorial-container py-14">
        <div className="mx-auto max-w-md rounded border border-outline-variant bg-surface-container-low p-8 text-center space-y-4">
          <h1 className="font-headline text-3xl font-medium text-on-surface">No active preview</h1>
          <p className="text-sm text-on-surface-variant">
            Open your cart and select Preview order to generate a server-verified confirmation snapshot.
          </p>
          <button
            type="button"
            onClick={onEditCart}
            className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
          >
            Back to cart
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="editorial-container py-10">
      <div className="mx-auto max-w-2xl space-y-6">
        <header className="space-y-2 border-b border-outline-variant pb-4">
          <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
            Order preview · Confirmation expires {new Date(preview.expires_at).toLocaleTimeString()}
          </p>
          <h1 className="font-display text-4xl font-medium text-on-surface">
            Review your {preview.restaurant_name} order
          </h1>
          <p className="text-sm text-on-surface-variant">
            No order has been placed yet. Verify delivery address, items, and server-calculated totals.
          </p>
        </header>

        <section className="rounded border border-outline-variant bg-surface-container-lowest p-5 space-y-2">
          <h2 className="text-sm font-bold uppercase tracking-wide text-on-surface-variant">
            Delivery address
          </h2>
          <p className="font-headline text-xl text-on-surface">{preview.address.label}</p>
          <p className="text-sm text-on-surface-variant">
            {preview.address.address_line}, {preview.address.city}
          </p>
          <p className="font-mono text-xs text-on-surface-variant">
            ETA: {preview.eta_minutes} min · Cart hash: {preview.cart_hash.slice(0, 16)}…
          </p>
        </section>

        <section className="rounded border border-outline-variant bg-surface-container-lowest p-5 space-y-3">
          <h2 className="font-headline text-2xl font-medium text-on-surface">Items &amp; kitchen notes</h2>
          {cart && cart.items.length > 0 ? (
            <ul className="divide-y divide-outline-variant text-sm">
              {cart.items.map((item) => (
                <li key={item.dish_id} className="flex justify-between gap-4 py-2.5">
                  <div>
                    <p className="font-bold text-on-surface">
                      {item.quantity}x {item.dish_name}
                    </p>
                    <p className="font-mono text-xs text-on-surface-variant">{item.dish_id}</p>
                  </div>
                  <span className="font-mono tabular-nums">{formatInr(item.line_total)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-on-surface-variant">
              Snapshot bound to confirmation <span className="font-mono">{preview.confirmation_id}</span>.
            </p>
          )}
          <CaveatNotice caveats={preview.caveats} />
        </section>

        <section className="rounded border border-outline-variant bg-surface-container-low p-5 space-y-2.5 text-sm">
          <div className="flex justify-between text-on-surface-variant">
            <span>Subtotal</span>
            <span className="font-mono tabular-nums">{formatInr(preview.subtotal)}</span>
          </div>
          <div className="flex justify-between text-on-surface-variant">
            <span>Delivery fee</span>
            <span className="font-mono tabular-nums">{formatInr(preview.delivery_fee)}</span>
          </div>
          <div className="flex justify-between text-on-surface-variant">
            <span>Platform fee</span>
            <span className="font-mono tabular-nums">{formatInr(preview.platform_fee)}</span>
          </div>
          <div className="flex justify-between text-on-surface-variant">
            <span>GST &amp; taxes</span>
            <span className="font-mono tabular-nums">{formatInr(preview.tax_amount)}</span>
          </div>
          <div className="flex justify-between border-t border-outline-variant pt-3 text-base font-bold text-on-surface">
            <span>Total to pay</span>
            <span className="font-mono tabular-nums">{formatInr(preview.total_amount)}</span>
          </div>
        </section>

        {preview.requires_high_value_approval && (
          <div className="rounded border border-warning bg-warning-container p-4 text-sm text-on-warning-container flex items-start gap-2.5">
            <span className="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">
              verified_user
            </span>
            <span>
              Orders above ₹2,000 require an explicit browser WebAuthn passkey step-up ceremony before
              placement.
            </span>
          </div>
        )}

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <button
            type="button"
            onClick={onEditCart}
            className="rounded-full border border-outline-variant bg-surface-container-low px-6 py-2.5 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
          >
            Edit cart
          </button>

          {preview.requires_high_value_approval ? (
            <button
              type="button"
              onClick={onProceedToHighValueApproval}
              className="inline-flex items-center justify-center gap-2 rounded-full bg-secondary px-6 py-2.5 text-sm font-bold text-on-secondary hover:opacity-90 cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                verified_user
              </span>
              Proceed to high-value approval
            </button>
          ) : (
            <button
              type="button"
              disabled={placing}
              onClick={onPlaceStandardOrder}
              className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 cursor-pointer"
            >
              {placing ? "Placing order..." : `Place order (${formatInr(preview.total_amount)})`}
            </button>
          )}
        </div>
      </div>
    </main>
  );
}
