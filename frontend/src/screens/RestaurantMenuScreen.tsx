import { useMemo, useState } from "react";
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
  addingDishId: string | null;
  onAddDish: (dish: MenuDish) => void;
  onOpenCart: () => void;
}

export function RestaurantMenuScreen({
  menu,
  loading,
  cart,
  addingDishId,
  onAddDish,
  onOpenCart,
}: RestaurantMenuScreenProps) {
  const [selectedFilter, setSelectedFilter] = useState<MenuFilter>("all");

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
              <span className="font-mono text-xs text-secondary">{menu.restaurant_id}</span>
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
                    className="flex flex-col gap-4 rounded border border-outline-variant bg-surface-container-lowest p-4 sm:flex-row"
                  >
                    <img
                      src={pickCuisineImage(dish.name, idx)}
                      alt={dish.name}
                      className="h-28 w-full shrink-0 rounded-sm object-cover sm:h-28 sm:w-28"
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
                          disabled={!menu.is_open || addingDishId === dish.id}
                          onClick={() => onAddDish(dish)}
                          className="inline-flex items-center gap-1.5 rounded-full bg-primary px-4 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 transition-colors cursor-pointer"
                        >
                          <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                            add
                          </span>
                          {addingDishId === dish.id ? "Adding..." : "Add to cart"}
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
                    <li key={item.dish_id} className="flex justify-between gap-3 py-2">
                      <span className="text-on-surface">
                        {item.quantity}x {item.dish_name}
                      </span>
                      <span className="font-mono tabular-nums">{formatInr(item.line_total)}</span>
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
    </main>
  );
}
