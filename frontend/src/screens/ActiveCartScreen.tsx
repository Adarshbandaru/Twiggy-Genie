import { CaveatNotice, DietBadge } from "../components/UiPrimitives";
import { formatInr, pickCuisineImage, type CartView } from "../types";

interface ActiveCartScreenProps {
  cart: CartView | null;
  loading: boolean;
  previewing: boolean;
  addingDishId: string | null;
  onIncrementDish: (dishId: string) => void;
  onAddMoreItems: () => void;
  onPreviewOrder: () => void;
}

export function ActiveCartScreen({
  cart,
  loading,
  previewing,
  addingDishId,
  onIncrementDish,
  onAddMoreItems,
  onPreviewOrder,
}: ActiveCartScreenProps) {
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
          <header className="border-b border-outline-variant pb-4">
            <p className="font-mono text-xs uppercase tracking-wider text-secondary">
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
          </header>

          <div className="space-y-4">
            {cart.items.map((item, idx) => (
              <article
                key={item.dish_id}
                className="flex flex-col gap-4 rounded border border-outline-variant bg-surface-container-lowest p-4 sm:flex-row sm:items-center"
              >
                <img
                  src={pickCuisineImage(item.dish_name, idx)}
                  alt={item.dish_name}
                  className="h-24 w-full shrink-0 rounded-sm object-cover sm:h-20 sm:w-20"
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

                <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                  <span className="font-mono text-sm font-medium text-on-surface tabular-nums">
                    {formatInr(item.line_total)}
                  </span>
                  <div className="inline-flex items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-2.5 py-1">
                    <span className="font-mono text-xs font-medium text-on-surface tabular-nums">
                      Qty {item.quantity}
                    </span>
                    <button
                      type="button"
                      aria-label={`Add one more ${item.dish_name}`}
                      disabled={addingDishId === item.dish_id || item.quantity >= 25}
                      onClick={() => onIncrementDish(item.dish_id)}
                      className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-40 cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                </div>
              </article>
            ))}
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
              Quantity cap: 25 per dish. Server-enforced MCP contract is additive.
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
                <dd className="font-mono tabular-nums">{formatInr(cart.total_amount)}</dd>
              </div>
            </dl>

            <CaveatNotice caveats={cart.caveats} />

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
              disabled={previewing}
              onClick={onPreviewOrder}
              className="w-full rounded-full bg-primary py-3 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 transition-colors cursor-pointer"
            >
              {previewing ? "Creating preview..." : "Preview order"}
            </button>
          </div>
        </aside>
      </div>
    </main>
  );
}
