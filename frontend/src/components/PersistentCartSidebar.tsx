import { formatInr, type CartView, type DeliveryAddress } from "../types";
import { OdometerValue } from "./UiPrimitives";

interface PersistentCartPanelProps {
  isAuthenticated: boolean;
  cart: CartView | null;
  defaultAddress: DeliveryAddress | null;
  mutatingDishId: string | null;
  clearingCart: boolean;
  previewing: boolean;
  onIncrementDish: (dishId: string) => void;
  onDecrementDish: (dishId: string, currentQty: number) => void;
  onRemoveDish: (dishId: string) => void;
  onOpenCart: () => void;
  onPreviewOrder: () => void;
  onOpenAddressSetup: () => void;
  onRequireAuth: () => void;
}

export function PersistentCartPanel({
  isAuthenticated,
  cart,
  defaultAddress,
  mutatingDishId,
  clearingCart,
  previewing,
  onIncrementDish,
  onDecrementDish,
  onRemoveDish,
  onOpenCart,
  onPreviewOrder,
  onOpenAddressSetup,
  onRequireAuth,
}: PersistentCartPanelProps) {
  const busy = Boolean(mutatingDishId) || clearingCart || previewing;

  if (!isAuthenticated) {
    return (
      <div className="sticky top-24 rounded-md border border-outline-variant bg-surface-container-low p-5 space-y-3">
        <h2 className="font-headline text-2xl font-medium text-on-surface">Your cart</h2>
        <p className="text-sm text-on-surface-variant">
          Browsing in read-only guest mode. Sign in or create a free account to add dishes, save
          preferences, and place orders.
        </p>
        <button
          type="button"
          onClick={onRequireAuth}
          className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
        >
          Sign in / Create account
        </button>
      </div>
    );
  }

  return (
    <div className="sticky top-24 rounded-md border border-outline-variant border-t-2 border-t-accent-border bg-surface-container-low p-5 space-y-4 shadow-sm">
      <div className="flex items-baseline justify-between border-b border-outline-variant pb-3">
        <div>
          <p className="font-mono text-[10px] font-bold uppercase tracking-[0.16em] text-accent-text">
            Order folio
          </p>
          <h2 className="font-headline text-2xl font-medium text-on-surface">Your basket</h2>
        </div>
        {cart && cart.items.length > 0 && (
          <button
            type="button"
            onClick={onOpenCart}
            className="text-xs font-bold text-primary hover:underline cursor-pointer"
          >
            Full view →
          </button>
        )}
      </div>

      {!cart || cart.items.length === 0 ? (
        <p className="text-sm text-on-surface-variant">
          Your cart is empty. Add dishes from any open kitchen or ask Genie to curate a meal.
        </p>
      ) : (
        <>
          <p className="text-xs font-bold uppercase tracking-wider text-accent-text">
            {cart.restaurant_name} · {cart.eta_minutes} min ETA
          </p>

          <ul className="divide-y divide-outline-variant text-sm">
            {cart.items.map((item) => (
              <li key={item.dish_id} className="space-y-1.5 py-2.5">
                <div className="flex justify-between gap-2">
                  <span className="font-bold text-on-surface">{item.dish_name}</span>
                  <span className="shrink-0 font-mono tabular-nums">{formatInr(item.line_total)}</span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <div className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-lowest px-1 py-0.5">
                    <button
                      type="button"
                      aria-label={`Decrease quantity of ${item.dish_name}`}
                      disabled={busy}
                      onClick={() => onDecrementDish(item.dish_id, item.quantity)}
                      className="inline-flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold text-on-surface hover:bg-surface-container disabled:opacity-40 cursor-pointer"
                    >
                      −
                    </button>
                    <span className="min-w-[20px] text-center font-mono text-xs tabular-nums">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      aria-label={`Increase quantity of ${item.dish_name}`}
                      disabled={busy || item.quantity >= 25}
                      onClick={() => onIncrementDish(item.dish_id)}
                      className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-40 cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                  <button
                    type="button"
                    aria-label={`Remove ${item.dish_name} from cart`}
                    disabled={busy}
                    onClick={() => onRemoveDish(item.dish_id)}
                    className="text-xs font-bold text-error hover:underline disabled:opacity-40 cursor-pointer"
                  >
                    Remove
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <dl className="space-y-1.5 border-t border-outline-variant pt-3 text-xs">
            <div className="flex justify-between text-on-surface-variant">
              <dt>Subtotal</dt>
              <dd className="font-mono tabular-nums">{formatInr(cart.subtotal)}</dd>
            </div>
            <div className="flex justify-between text-on-surface-variant">
              <dt>Delivery + Platform</dt>
              <dd className="font-mono tabular-nums">
                {formatInr(Number(cart.delivery_fee) + Number(cart.platform_fee))}
              </dd>
            </div>
            <div className="flex justify-between text-on-surface-variant">
              <dt>GST (5%)</dt>
              <dd className="font-mono tabular-nums">{formatInr(cart.tax_amount)}</dd>
            </div>
            <div className="flex justify-between border-t border-outline-variant pt-2 text-sm font-bold text-on-surface">
              <dt>Total</dt>
              <dd className="font-mono tabular-nums">
                <OdometerValue value={formatInr(cart.total_amount)} />
              </dd>
            </div>
          </dl>

          {!defaultAddress && (
            <div className="rounded border border-error bg-error-container p-2.5 text-xs text-on-error-container space-y-1.5">
              <p className="font-bold">Delivery address required</p>
              <button
                type="button"
                onClick={onOpenAddressSetup}
                className="rounded-full bg-primary px-3 py-1 text-[11px] font-bold text-on-primary cursor-pointer"
              >
                Set delivery location
              </button>
            </div>
          )}

          <button
            type="button"
            disabled={busy || !defaultAddress}
            onClick={onPreviewOrder}
            className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 cursor-pointer"
          >
            {previewing
              ? "Creating preview..."
              : !defaultAddress
                ? "Set delivery location to preview"
                : "Preview order"}
          </button>
        </>
      )}
    </div>
  );
}

interface MobileFloatingCartBarProps {
  cart: CartView | null;
  onOpenSheet: () => void;
}

export function MobileFloatingCartBar({ cart, onOpenSheet }: MobileFloatingCartBarProps) {
  if (!cart || cart.items.length === 0) return null;
  const count = cart.items.reduce((acc, i) => acc + i.quantity, 0);

  return (
    <div className="fixed inset-x-0 bottom-3 z-40 px-4 lg:hidden">
      <button
        type="button"
        onClick={onOpenSheet}
        className="mx-auto flex w-full max-w-md items-center justify-between rounded-full border border-accent-border bg-primary px-5 py-3 text-sm font-bold text-on-primary shadow-lg cursor-pointer"
      >
        <span className="inline-flex items-center gap-2">
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            shopping_bag
          </span>
          {count} {count === 1 ? "item" : "items"} · {formatInr(cart.total_amount)}
        </span>
        <span className="font-mono text-xs uppercase tracking-wider">View cart ↑</span>
      </button>
    </div>
  );
}
