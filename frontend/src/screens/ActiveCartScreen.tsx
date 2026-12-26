import { useState } from "react";
import { FoodImage } from "../components/FoodImage";
import { CaveatNotice, DietBadge, OdometerValue } from "../components/UiPrimitives";
import { formatInr, pickCuisineImage, type CartView, type DeliveryAddress } from "../types";

interface ActiveCartScreenProps {
  cart: CartView | null;
  defaultAddress: DeliveryAddress | null;
  loading: boolean;
  previewing: boolean;
  mutatingDishId: string | null;
  clearingCart: boolean;
  onIncrementDish: (dishId: string) => void;
  onDecrementDish: (dishId: string, currentQty: number) => void;
  onRemoveDish: (dishId: string) => void;
  onClearCart: () => void;
  onOpenAddressSetup: () => void;
  onAddMoreItems: () => void;
  onPreviewOrder: () => void;
}

export function ActiveCartScreen({
  cart,
  defaultAddress,
  loading,
  previewing,
  mutatingDishId,
  clearingCart,
  onIncrementDish,
  onDecrementDish,
  onRemoveDish,
  onClearCart,
  onOpenAddressSetup,
  onAddMoreItems,
  onPreviewOrder,
}: ActiveCartScreenProps) {
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const anyBusy = Boolean(mutatingDishId) || clearingCart || previewing;

  if (loading) {
    return (
      <main className="editorial-container py-10">
        <div className="h-64 rounded border border-outline-variant bg-surface-container-low animate-pulse" />
      </main>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <main className="editorial-container py-14">
        <div className="mx-auto max-w-md rounded border border-outline-variant bg-surface-container-low p-8 text-center space-y-4">
          <h1 className="font-headline text-3xl font-medium text-on-surface">Your cart is empty</h1>
          <p className="text-sm text-on-surface-variant">
            Browse open kitchens or ask Genie to build a meal tailored to your dietary preferences.
          </p>
          <button
            type="button"
            onClick={onAddMoreItems}
            className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
          >
            Explore kitchens
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="editorial-container py-8">
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <section className="space-y-5 lg:col-span-8">
          <header className="flex flex-wrap items-start justify-between gap-4 border-b border-outline-variant pb-4">
            <div>
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
                Active cart · {cart.restaurant_id}
              </p>
              <h1 className="font-display text-4xl font-medium text-on-surface">
                {cart.restaurant_name}
              </h1>
              <p className="text-sm text-on-surface-variant">
                Estimated delivery in <span className="font-mono tabular-nums">{cart.eta_minutes} min</span>
                {cart.budget !== null && (
                  <>
                    {" · "}Budget: <span className="font-mono tabular-nums">{formatInr(cart.budget)}</span>{" "}
                    ({cart.within_budget ? "within budget" : "over budget"})
                  </>
                )}
              </p>
            </div>
            <button
              type="button"
              disabled={anyBusy}
              onClick={() => setConfirmClearOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-error bg-surface-container-lowest px-4 py-1.5 text-xs font-bold text-error hover:bg-error-container disabled:opacity-50 cursor-pointer"
            >
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                delete_sweep
              </span>
              {clearingCart ? "Clearing..." : "Clear cart"}
            </button>
          </header>

          <div className="space-y-4">
            {cart.items.map((item, idx) => {
              const rowBusy = mutatingDishId === item.dish_id || clearingCart;
              return (
                <article
                  key={item.dish_id}
                  className="tg-card flex flex-col gap-4 rounded-md border border-outline-variant bg-surface-container-lowest p-4 sm:flex-row sm:items-center"
                >
                  <FoodImage
                    src={pickCuisineImage(item.dish_name, idx)}
                    alt={item.dish_name}
                    className="aspect-[4/3] w-full shrink-0 rounded-sm object-cover sm:h-20 sm:w-20 sm:aspect-square"
                  />
                  <div className="flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-bold text-on-surface">{item.dish_name}</h2>
                      <DietBadge vegType={item.veg_type} />
                    </div>
                    <p className="font-mono text-xs text-on-surface-variant tabular-nums">
                      {item.dish_id} · {formatInr(item.unit_price)} each
                    </p>
                    <p className="text-xs text-on-surface-variant">
                      Declared allergens:{" "}
                      {item.allergens.length > 0 ? item.allergens.join(", ") : "None declared (unverified)"}
                    </p>
                    <CaveatNotice caveats={item.caveats} />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 sm:flex-col sm:items-end">
                    <span className="font-mono text-sm font-medium text-on-surface tabular-nums">
                      {formatInr(item.line_total)}
                    </span>
                    <div className="flex items-center gap-2">
                      <div className="inline-flex items-center gap-1.5 rounded-full border border-outline-variant bg-surface-container-low px-1.5 py-1">
                        <button
                          type="button"
                          aria-label={
                            item.quantity === 1
                              ? `Decrease quantity and remove ${item.dish_name}`
                              : `Decrease quantity of ${item.dish_name}`
                          }
                          disabled={rowBusy || anyBusy}
                          onClick={() => onDecrementDish(item.dish_id, item.quantity)}
                          className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-outline-variant bg-surface-container-lowest text-sm font-bold text-on-surface hover:bg-surface-container disabled:opacity-40 cursor-pointer"
                        >
                          −
                        </button>
                        <span
                          className="min-w-[24px] text-center font-mono text-xs font-medium text-on-surface tabular-nums"
                          aria-label={`Quantity ${item.quantity}`}
                        >
                          {item.quantity}
                        </span>
                        <button
                          type="button"
                          aria-label={`Increase quantity of ${item.dish_name}`}
                          disabled={rowBusy || anyBusy || item.quantity >= 25}
                          onClick={() => onIncrementDish(item.dish_id)}
                          className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-primary text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-40 cursor-pointer"
                        >
                          +
                        </button>
                      </div>

                      <button
                        type="button"
                        aria-label={`Remove ${item.dish_name} from cart`}
                        disabled={rowBusy || anyBusy}
                        onClick={() => onRemoveDish(item.dish_id)}
                        className="inline-flex h-9 items-center gap-1 rounded-full border border-outline-variant bg-surface-container-lowest px-3 text-xs font-bold text-error hover:border-error hover:bg-error-container disabled:opacity-40 cursor-pointer"
                      >
                        <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                          delete
                        </span>
                        <span className="sr-only sm:not-sr-only">Remove</span>
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <button
              type="button"
              onClick={onAddMoreItems}
              className="rounded-full border border-outline-variant bg-surface-container-low px-5 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
            >
              Add more items
            </button>
            <p className="text-xs text-on-surface-variant">
              Quantity cap: 25 per dish. Reducing to 0 removes the item cleanly.
            </p>
          </div>
        </section>

        {/* Order summary aside */}
        <aside className="lg:col-span-4">
          <div className="sticky top-24 rounded border border-outline-variant bg-surface-container-low p-6 space-y-4">
            <h2 className="font-headline text-2xl font-medium text-on-surface">Order summary</h2>
            <dl className="space-y-2.5 text-sm">
              <div className="flex justify-between text-on-surface-variant">
                <dt>Item total</dt>
                <dd className="font-mono tabular-nums">{formatInr(cart.subtotal)}</dd>
              </div>
              <div className="flex justify-between text-on-surface-variant">
                <dt>Delivery fee</dt>
                <dd className="font-mono tabular-nums">{formatInr(cart.delivery_fee)}</dd>
              </div>
              <div className="flex justify-between text-on-surface-variant">
                <dt>Platform fee</dt>
                <dd className="font-mono tabular-nums">{formatInr(cart.platform_fee)}</dd>
              </div>
              <div className="flex justify-between text-on-surface-variant">
                <dt>GST &amp; taxes</dt>
                <dd className="font-mono tabular-nums">{formatInr(cart.tax_amount)}</dd>
              </div>
              <div className="flex justify-between border-t border-outline-variant pt-3 text-base font-bold text-on-surface">
                <dt>Total to pay</dt>
                <dd className="font-mono tabular-nums">
                  <OdometerValue value={formatInr(cart.total_amount)} />
                </dd>
              </div>
            </dl>

            <CaveatNotice caveats={cart.caveats} />

            {defaultAddress ? (
              <div className="rounded border border-outline-variant bg-surface-container-lowest p-3 text-xs space-y-0.5">
                <p className="font-bold text-on-surface">
                  Deliver to: {defaultAddress.label} ({defaultAddress.city})
                </p>
                <p className="text-on-surface-variant">{defaultAddress.address_line}</p>
                <p className="font-mono text-[11px] text-on-surface-variant">
                  {defaultAddress.lat.toFixed(4)}, {defaultAddress.lng.toFixed(4)}
                </p>
              </div>
            ) : (
              <div className="rounded border border-error bg-error-container p-3 text-xs text-on-error-container space-y-2">
                <p className="font-bold">Delivery location incomplete</p>
                <p>
                  Add a valid delivery address and coordinates before previewing or placing your order.
                </p>
                <button
                  type="button"
                  onClick={onOpenAddressSetup}
                  className="rounded-full bg-primary px-3.5 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container cursor-pointer"
                >
                  Set delivery location
                </button>
              </div>
            )}

            {cart.requires_high_value_approval && (
              <div className="rounded border border-warning bg-warning-container p-3 text-xs text-on-warning-container flex items-start gap-2">
                <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
                  verified_user
                </span>
                <span>
                  <strong className="font-bold">High-value order: </strong>
                  Because this total exceeds ₹2,000, you will complete an explicit WebAuthn passkey approval
                  before placement.
                </span>
              </div>
            )}

            <button
              type="button"
              disabled={anyBusy || !defaultAddress}
              onClick={onPreviewOrder}
              className="w-full rounded-full bg-primary py-3 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 transition-colors cursor-pointer"
            >
              {previewing ? "Creating preview..." : !defaultAddress ? "Set delivery location to preview" : "Preview order"}
            </button>
          </div>
        </aside>
      </div>

      {/* Accessible clear-cart confirmation dialog */}
      {confirmClearOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="clear-cart-dialog-title"
            className="w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest p-6 space-y-4"
          >
            <h2 id="clear-cart-dialog-title" className="font-headline text-2xl font-medium text-on-surface">
              Clear your cart?
            </h2>
            <p className="text-sm text-on-surface-variant">
              This will remove all items from {cart.restaurant_name} and discard any pending order preview.
            </p>
            <div className="flex justify-end gap-2 pt-2 border-t border-outline-variant">
              <button
                type="button"
                onClick={() => setConfirmClearOpen(false)}
                className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Keep items
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirmClearOpen(false);
                  onClearCart();
                }}
                className="rounded-full bg-error px-4 py-2 text-sm font-bold text-on-error hover:opacity-90 cursor-pointer"
              >
                Clear cart
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
