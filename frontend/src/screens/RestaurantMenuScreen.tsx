import { useMemo, useState } from "react";
import { FoodImage } from "../components/FoodImage";
import { CaveatNotice, DietBadge } from "../components/UiPrimitives";
import {
  formatInr,
  pickCuisineImage,
  type CartView,
  type MenuDish,
  type MenuResponse,
} from "../types";

type MenuFilter = "all" | "mild" | "spicy" | "quick" | "jain";

interface RestaurantMenuScreenProps {
  menu: MenuResponse | null;
  loading: boolean;
  cart: CartView | null;
  mutatingDishId: string | null;
  clearingCart: boolean;
  replaceConflict: { dishId: string; dishName: string } | null;
  onAddDish: (dish: MenuDish) => void;
  onIncrementDish: (dishId: string) => void;
  onDecrementDish: (dishId: string, currentQty: number) => void;
  onRemoveDish: (dishId: string) => void;
  onCancelReplaceConflict: () => void;
  onConfirmReplaceConflict: () => void;
  onOpenCart: () => void;
}

export function RestaurantMenuScreen({
  menu,
  loading,
  cart,
  mutatingDishId,
  clearingCart,
  replaceConflict,
  onAddDish,
  onIncrementDish,
  onDecrementDish,
  onRemoveDish,
  onCancelReplaceConflict,
  onConfirmReplaceConflict,
  onOpenCart,
}: RestaurantMenuScreenProps) {
  const [selectedFilter, setSelectedFilter] = useState<MenuFilter>("all");
  const cartBusy = Boolean(mutatingDishId) || clearingCart;

  const filterOptions: { id: MenuFilter; label: string }[] = [
    { id: "all", label: "All dishes" },
    { id: "mild", label: "Mild (0–2)" },
    { id: "spicy", label: "Spicy (3–5)" },
    { id: "quick", label: "Quick (≤20 min)" },
    { id: "jain", label: "Jain-friendly" },
  ];

  const filteredDishes = useMemo(() => {
    if (!menu) return [];
    return menu.dishes.filter((d) => {
      if (selectedFilter === "mild") return d.spice_level <= 2;
      if (selectedFilter === "spicy") return d.spice_level >= 3;
      if (selectedFilter === "quick") return d.prep_minutes <= 20;
      if (selectedFilter === "jain") return d.jain_friendly;
      return true;
    });
  }, [menu, selectedFilter]);

  const qtyByDish = useMemo(() => {
    const map = new Map<string, number>();
    for (const item of cart?.items ?? []) {
      map.set(item.dish_id, item.quantity);
    }
    return map;
  }, [cart]);

  if (loading) {
    return (
      <main className="editorial-container py-10 space-y-4">
        <div className="h-24 rounded border border-outline-variant bg-surface-container-low animate-pulse" />
        <div className="h-64 rounded border border-outline-variant bg-surface-container-low animate-pulse" />
      </main>
    );
  }

  if (!menu) {
    return (
      <main className="editorial-container py-12">
        <div className="rounded border border-outline-variant bg-surface-container-low p-8 text-center text-sm text-on-surface-variant">
          No restaurant menu loaded. Choose a kitchen from Explore.
        </div>
      </main>
    );
  }

  return (
    <main className="editorial-container py-8">
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <header className="space-y-3 border-b border-outline-variant pb-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-medium text-accent-text">{menu.restaurant_id}</span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  menu.is_open
                    ? "bg-success-container text-on-success-container"
                    : "bg-error-container text-on-error-container"
                }`}
              >
                {menu.is_open ? "Open" : "Closed"}
              </span>
              <span className="rounded-full bg-surface-container px-2.5 py-0.5 text-[11px] font-bold text-on-surface-variant">
                Filtered: {menu.applied_diet}
              </span>
            </div>
            <h1 className="font-display text-4xl font-medium text-on-surface">{menu.restaurant_name}</h1>
            <p className="text-sm text-on-surface-variant">{menu.untrusted_description}</p>
            <p className="rounded border border-outline-variant bg-surface-container-low px-3 py-2 text-xs text-on-surface-variant">
              <span className="font-bold text-on-surface">Allergen notice: </span>
              {menu.allergens_notice}
            </p>
          </header>

          {/* Real dish filter chips */}
          <div className="flex flex-wrap gap-2">
            {filterOptions.map((opt) => (
              <button
                key={opt.id}
                type="button"
                aria-pressed={selectedFilter === opt.id}
                onClick={() => setSelectedFilter(opt.id)}
                className={`rounded-full border px-4 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
                  selectedFilter === opt.id
                    ? "border-primary bg-primary text-on-primary"
                    : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {/* Dishes list */}
          {filteredDishes.length === 0 ? (
            <div className="rounded border border-outline-variant bg-surface-container-low p-8 text-center text-sm text-on-surface-variant">
              No dishes matched your authenticated diet/allergen restrictions for this filter.
            </div>
          ) : (
            <div className="space-y-4">
              {filteredDishes.map((dish, idx) => {
                const inCartQty = qtyByDish.get(dish.id) ?? 0;
                return (
                  <article
                    key={dish.id}
                    className="tg-card flex flex-col gap-4 rounded-md border border-outline-variant bg-surface-container-lowest p-4 transition-colors hover:border-accent-border sm:flex-row"
                  >
                    <FoodImage
                      src={pickCuisineImage(dish.name, idx)}
                      alt={dish.name}
                      className="aspect-[4/3] w-full shrink-0 rounded-sm object-cover sm:h-28 sm:w-28 sm:aspect-square"
                    />
                    <div className="flex flex-1 flex-col gap-2">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h2 className="text-base font-bold text-on-surface">{dish.name}</h2>
                            <DietBadge vegType={dish.veg_type} />
                            {inCartQty > 0 && (
                              <span className="rounded-full bg-success-container px-2.5 py-0.5 text-[11px] font-bold text-on-success-container">
                                {inCartQty} in cart
                              </span>
                            )}
                          </div>
                          <p className="mt-0.5 font-mono text-[11px] text-on-surface-variant">
                            {dish.id} · {dish.prep_minutes} min · Spice {dish.spice_level}/5 · {dish.rating.toFixed(1)} ★ · Catalog text (untrusted)
                          </p>
                        </div>
                        <span className="shrink-0 font-mono text-sm font-medium text-on-surface tabular-nums">
                          {formatInr(dish.price)}
                        </span>
                      </div>

                      <p className="text-xs text-on-surface-variant">
                        Declared allergens:{" "}
                        {dish.allergens.length > 0 ? dish.allergens.join(", ") : "None declared (unverified)"}
                      </p>

                      <CaveatNotice caveats={dish.caveats} />

                      <div className="mt-auto flex items-center justify-end pt-1">
                        <button
                          type="button"
                          disabled={!menu.is_open || cartBusy}
                          onClick={() => onAddDish(dish)}
                          className="inline-flex items-center gap-1.5 rounded-full bg-primary px-4 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 transition-colors cursor-pointer"
                        >
                          <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                            add
                          </span>
                          {mutatingDishId === dish.id ? "Adding..." : "Add to cart"}
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* Sticky Your Selection aside */}
        <aside className="lg:col-span-4">
          <div className="sticky top-24 rounded border border-outline-variant bg-surface-container-low p-5 space-y-4">
            <h2 className="font-headline text-2xl font-medium text-on-surface">Your selection</h2>
            {!cart || cart.items.length === 0 ? (
              <p className="text-sm text-on-surface-variant">
                Add dishes from {menu.restaurant_name} to begin your order.
              </p>
            ) : (
              <>
                <ul className="divide-y divide-outline-variant text-sm">
                  {cart.items.map((item) => (
                    <li key={item.dish_id} className="space-y-2 py-2.5">
                      <div className="flex justify-between gap-3">
                        <span className="font-bold text-on-surface">{item.dish_name}</span>
                        <span className="shrink-0 font-mono tabular-nums">{formatInr(item.line_total)}</span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <div className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-lowest px-1 py-0.5">
                          <button
                            type="button"
                            aria-label={`Decrease quantity of ${item.dish_name}`}
                            disabled={cartBusy}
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
                            disabled={cartBusy || item.quantity >= 25}
                            onClick={() => onIncrementDish(item.dish_id)}
                            className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-40 cursor-pointer"
                          >
                            +
                          </button>
                        </div>
                        <button
                          type="button"
                          aria-label={`Remove ${item.dish_name} from cart`}
                          disabled={cartBusy}
                          onClick={() => onRemoveDish(item.dish_id)}
                          className="text-xs font-bold text-error hover:underline disabled:opacity-40 cursor-pointer"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
                <div className="flex justify-between border-t border-outline-variant pt-3 text-sm font-bold text-on-surface">
                  <span>Total</span>
                  <span className="font-mono tabular-nums">{formatInr(cart.total_amount)}</span>
                </div>
                <button
                  type="button"
                  onClick={onOpenCart}
                  className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container transition-colors cursor-pointer"
                >
                  Open full cart
                </button>
              </>
            )}
          </div>
        </aside>
      </div>

      {/* Switch-restaurant confirmation modal */}
      {replaceConflict && cart && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="replace-cart-title"
            className="w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest p-6 space-y-4"
          >
            <h2 id="replace-cart-title" className="font-headline text-2xl font-medium text-on-surface">
              Replace cart items?
            </h2>
            <p className="text-sm text-on-surface-variant">
              Your cart already has items from <strong>{cart.restaurant_name}</strong>. Replace it to add{" "}
              <strong>{replaceConflict.dishName}</strong> from <strong>{menu.restaurant_name}</strong>?
            </p>
            <div className="flex justify-end gap-2 pt-2 border-t border-outline-variant">
              <button
                type="button"
                onClick={onCancelReplaceConflict}
                className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Keep current cart
              </button>
              <button
                type="button"
                disabled={cartBusy}
                onClick={onConfirmReplaceConflict}
                className="rounded-full bg-primary px-4 py-2 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 cursor-pointer"
              >
                Replace cart &amp; add
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
