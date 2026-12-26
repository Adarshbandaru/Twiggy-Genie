import { useMemo, useState } from "react";
import { FoodImage } from "../components/FoodImage";
import { PersistentCartPanel } from "../components/PersistentCartSidebar";
import {
  pickCuisineImage,
  type CartView,
  type DeliveryAddress,
  type RestaurantSummary,
  type UserProfile,
} from "../types";

export interface ExploreFilterParams {
  cuisine?: string;
  maxPriceBand?: number;
  minRating?: number;
  maxEtaMinutes?: number;
  maxDishPrice?: number;
  spice?: "mild" | "spicy";
  q?: string;
  sortBy?: "rating" | "eta" | "price_asc" | "price_desc" | "name_asc";
}

interface DiscoveryScreenProps {
  isAuthenticated: boolean;
  profile: UserProfile;
  restaurants: RestaurantSummary[];
  loading: boolean;
  cart: CartView | null;
  defaultAddress: DeliveryAddress | null;
  mutatingDishId: string | null;
  clearingCart: boolean;
  previewing: boolean;
  onRefresh: (filters: ExploreFilterParams) => void;
  onSelectRestaurant: (restaurant: RestaurantSummary) => void;
  onAskGenieCompare: (prompt: string) => void;
  onIncrementDish: (dishId: string) => void;
  onDecrementDish: (dishId: string, qty: number) => void;
  onRemoveDish: (dishId: string) => void;
  onOpenCart: () => void;
  onPreviewOrder: () => void;
  onOpenAddressSetup: () => void;
  onRequireAuth: () => void;
}

type SortOption = "rating" | "eta" | "price_asc" | "price_desc" | "name_asc";

export function DiscoveryScreen({
  isAuthenticated,
  profile,
  restaurants,
  loading,
  cart,
  defaultAddress,
  mutatingDishId,
  clearingCart,
  previewing,
  onRefresh,
  onSelectRestaurant,
  onAskGenieCompare,
  onIncrementDish,
  onDecrementDish,
  onRemoveDish,
  onOpenCart,
  onPreviewOrder,
  onOpenAddressSetup,
  onRequireAuth,
}: DiscoveryScreenProps) {
  const [selectedCuisine, setSelectedCuisine] = useState<string>("");
  const [priceBand, setPriceBand] = useState<number | null>(null);
  const [within30, setWithin30] = useState(false);
  const [rated4Plus, setRated4Plus] = useState(false);
  const [under200, setUnder200] = useState(false);
  const [spice, setSpice] = useState<"mild" | "spicy" | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortBy, setSortBy] = useState<SortOption>("rating");
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const cuisines = useMemo(() => {
    const uniq = new Set(restaurants.map((r) => r.cuisine));
    return Array.from(uniq).sort();
  }, [restaurants]);

  const compared = useMemo(
    () => restaurants.filter((r) => compareIds.includes(r.id)),
    [restaurants, compareIds],
  );

  function buildParams(overrides: Partial<{
    cuisine: string;
    priceBand: number | null;
    within30: boolean;
    rated4Plus: boolean;
    under200: boolean;
    spice: "mild" | "spicy" | null;
    q: string;
    sortBy: SortOption;
  }> = {}): ExploreFilterParams {
    const c = overrides.cuisine !== undefined ? overrides.cuisine : selectedCuisine;
    const pb = overrides.priceBand !== undefined ? overrides.priceBand : priceBand;
    const w30 = overrides.within30 !== undefined ? overrides.within30 : within30;
    const r4 = overrides.rated4Plus !== undefined ? overrides.rated4Plus : rated4Plus;
    const u200 = overrides.under200 !== undefined ? overrides.under200 : under200;
    const sp = overrides.spice !== undefined ? overrides.spice : spice;
    const q = overrides.q !== undefined ? overrides.q : searchQuery;
    const sb = overrides.sortBy !== undefined ? overrides.sortBy : sortBy;

    return {
      ...(c ? { cuisine: c } : {}),
      ...(pb !== null ? { maxPriceBand: pb } : {}),
      ...(w30 ? { maxEtaMinutes: 30 } : {}),
      ...(r4 ? { minRating: 4.0 } : {}),
      ...(u200 ? { maxDishPrice: 200 } : {}),
      ...(sp ? { spice: sp } : {}),
      ...(q.trim() ? { q: q.trim() } : {}),
      sortBy: sb,
    };
  }

  function toggleCompare(id: string) {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 3 ? [...prev, id] : prev,
    );
  }

  function clearAllFilters() {
    setSearchQuery("");
    setSelectedCuisine("");
    setPriceBand(null);
    setWithin30(false);
    setRated4Plus(false);
    setUnder200(false);
    setSpice(null);
    setSortBy("rating");
    onRefresh({ sortBy: "rating" });
  }

  const hasActiveFilters =
    Boolean(selectedCuisine) ||
    priceBand !== null ||
    within30 ||
    rated4Plus ||
    under200 ||
    spice !== null ||
    Boolean(searchQuery.trim());

  return (
    <main className="editorial-container py-8">
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <header className="space-y-2 border-b border-outline-variant pb-5">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
              Live catalog · {profile.city}
            </p>
            <h1 className="font-display text-4xl font-medium text-on-surface">
              Explore kitchens in {profile.city}
            </h1>
            <p className="text-sm text-on-surface-variant">
              Server-backed filters over live dataset ratings, ETAs, prices, and spice levels.
            </p>
          </header>

          {/* Search & sort controls */}
          <section aria-label="Search and sort" className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <span
                className="material-symbols-outlined pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[18px] text-on-surface-variant"
                aria-hidden="true"
              >
                search
              </span>
              <input
                id="discovery-search"
                name="restaurant_search"
                type="search"
                aria-label="Search restaurants or cuisines"
                value={searchQuery}
                onChange={(e) => {
                  const nextQ = e.target.value;
                  setSearchQuery(nextQ);
                  onRefresh(buildParams({ q: nextQ }));
                }}
                placeholder="Search by restaurant name, cuisine, or ID..."
                className="w-full rounded-full border border-outline-variant bg-surface-container-lowest py-2 pl-10 pr-4 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>
            <label htmlFor="discovery-sort" className="inline-flex items-center gap-2 text-xs font-bold text-on-surface-variant">
              <span className="whitespace-nowrap">Sort by</span>
              <select
                id="discovery-sort"
                name="restaurant_sort"
                aria-label="Sort restaurants"
                value={sortBy}
                onChange={(e) => {
                  const next = e.target.value as SortOption;
                  setSortBy(next);
                  onRefresh(buildParams({ sortBy: next }));
                }}
                className="rounded-full border border-outline-variant bg-surface-container-lowest px-3.5 py-2 text-xs font-bold text-on-surface focus:border-primary focus:outline-none"
              >
                <option value="rating">Rating (high to low)</option>
                <option value="eta">Fastest ETA</option>
                <option value="price_asc">Price (low to high)</option>
                <option value="price_desc">Price (high to low)</option>
                <option value="name_asc">Name (A–Z)</option>
              </select>
            </label>
          </section>

          {/* Server-backed filter chip bar */}
          <section aria-label="Filters" className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              aria-pressed={within30}
              onClick={() => {
                const next = !within30;
                setWithin30(next);
                onRefresh(buildParams({ within30: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                within30
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Within 30 min
            </button>

            <button
              type="button"
              aria-pressed={rated4Plus}
              onClick={() => {
                const next = !rated4Plus;
                setRated4Plus(next);
                onRefresh(buildParams({ rated4Plus: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                rated4Plus
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Rated 4+
            </button>

            <button
              type="button"
              aria-pressed={under200}
              onClick={() => {
                const next = !under200;
                setUnder200(next);
                onRefresh(buildParams({ under200: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                under200
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Under ₹200
            </button>

            <button
              type="button"
              aria-pressed={spice === "mild"}
              onClick={() => {
                const next = spice === "mild" ? null : "mild";
                setSpice(next);
                onRefresh(buildParams({ spice: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                spice === "mild"
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Mild
            </button>

            <button
              type="button"
              aria-pressed={spice === "spicy"}
              onClick={() => {
                const next = spice === "spicy" ? null : "spicy";
                setSpice(next);
                onRefresh(buildParams({ spice: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                spice === "spicy"
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Spicy
            </button>

            <button
              type="button"
              aria-pressed={priceBand === 2}
              onClick={() => {
                const next = priceBand === 2 ? null : 2;
                setPriceBand(next);
                onRefresh(buildParams({ priceBand: next }));
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                priceBand === 2
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
              }`}
            >
              Budget (₹–₹₹)
            </button>

            {selectedCuisine && (
              <button
                type="button"
                onClick={() => {
                  setSelectedCuisine("");
                  onRefresh(buildParams({ cuisine: "" }));
                }}
                className="inline-flex items-center gap-1 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-bold text-on-secondary-container cursor-pointer"
              >
                {selectedCuisine}
                <span className="material-symbols-outlined text-[15px]" aria-hidden="true">close</span>
              </button>
            )}

            {cuisines.slice(0, 5).map((c) => {
              if (selectedCuisine === c) return null;
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => {
                    setSelectedCuisine(c);
                    onRefresh(buildParams({ cuisine: c }));
                  }}
                  className="rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                >
                  {c}
                </button>
              );
            })}

            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearAllFilters}
                className="text-xs font-bold text-error hover:underline cursor-pointer"
              >
                Clear filters
              </button>
            )}

            {isAuthenticated && (
              <button
                type="button"
                onClick={() =>
                  onAskGenieCompare(
                    compared.length >= 2
                      ? `Compare ${compared.map((r) => `${r.name} (${r.id})`).join(" and ")} for ${profile.diet} dining`
                      : `Help me narrow down the best ${profile.diet} restaurants in ${profile.city}`,
                  )
                }
                className="ml-auto rounded-full bg-primary px-4 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container cursor-pointer"
              >
                Ask Genie to compare
              </button>
            )}
          </section>

          {/* Side-by-side comparison band */}
          {compared.length > 0 && (
            <section className="rounded border border-outline-variant bg-surface-container-low p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-headline text-2xl font-medium text-on-surface">
                  Comparison ({compared.length}/3)
                </h2>
                <button
                  type="button"
                  onClick={() => setCompareIds([])}
                  className="text-xs font-bold text-primary hover:underline cursor-pointer"
                >
                  Clear selection
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-outline-variant text-xs uppercase text-on-surface-variant">
                    <tr>
                      <th className="py-2 pr-4">Kitchen</th>
                      <th className="py-2 pr-4">Cuisine</th>
                      <th className="py-2 pr-4">Rating</th>
                      <th className="py-2 pr-4">ETA</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant">
                    {compared.map((r) => (
                      <tr key={r.id}>
                        <td className="py-2.5 pr-4 font-bold text-on-surface">
                          {r.name} <span className="font-mono text-xs text-on-surface-variant">{r.id}</span>
                        </td>
                        <td className="py-2.5 pr-4 text-on-surface-variant">{r.cuisine}</td>
                        <td className="py-2.5 pr-4 font-mono tabular-nums">{r.rating.toFixed(1)} ★</td>
                        <td className="py-2.5 pr-4 font-mono">{r.eta_minutes ?? "—"} min</td>
                        <td className="py-2.5">
                          <button
                            type="button"
                            onClick={() => onSelectRestaurant(r)}
                            className="text-xs font-bold text-primary hover:underline cursor-pointer"
                          >
                            View menu
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {/* Restaurant grid */}
          {loading ? (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="h-44 rounded border border-outline-variant bg-surface-container-low animate-pulse" />
              ))}
            </div>
          ) : restaurants.length === 0 ? (
            <div className="rounded border border-outline-variant bg-surface-container-low p-8 text-center space-y-3 text-sm text-on-surface-variant">
              <p>No open restaurants matched your current filters in {profile.city}.</p>
              <button
                type="button"
                onClick={clearAllFilters}
                className="rounded-full border border-outline-variant bg-surface-container-lowest px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Clear filters
              </button>
            </div>
          ) : (
            <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
              {restaurants.map((r, idx) => {
                const isSelected = compareIds.includes(r.id);
                return (
                  <article
                    key={r.id}
                    className="tg-card group flex flex-col overflow-hidden rounded-md border border-outline-variant bg-surface-container-lowest hover:border-accent-border"
                  >
                    <div className="relative aspect-[16/10] w-full overflow-hidden bg-surface-container">
                      <FoodImage
                        src={pickCuisineImage(`${r.cuisine} ${r.name}`, idx)}
                        alt={`${r.name} — ${r.cuisine}`}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                      />
                      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-black/55 to-transparent" />
                      <span className="absolute bottom-2.5 left-3 rounded-full bg-surface-container-lowest/90 px-2.5 py-0.5 font-mono text-[11px] font-bold text-on-surface backdrop-blur-sm">
                        {r.rating.toFixed(1)} ★ · {r.eta_minutes ?? "—"} min
                      </span>
                    </div>
                    <div className="flex flex-1 flex-col gap-2 p-4">
                      <div className="flex items-baseline justify-between gap-2">
                        <h3 className="font-headline text-2xl font-medium text-on-surface group-hover:text-primary">
                          {r.name}
                        </h3>
                        <span className="font-mono text-xs text-accent-text">{"₹".repeat(r.price_band)}</span>
                      </div>
                      <p className="text-xs font-bold uppercase tracking-wide text-accent-text">
                        {r.cuisine} · <span className="font-mono">{r.id}</span>
                      </p>
                      <p className="line-clamp-2 text-sm text-on-surface-variant">{r.untrusted_description}</p>
                      <div className="mt-auto flex flex-wrap items-center gap-2 pt-3">
                        <button
                          type="button"
                          onClick={() => onSelectRestaurant(r)}
                          className="rounded-full bg-primary px-4 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container cursor-pointer"
                        >
                          View menu
                        </button>
                        <button
                          type="button"
                          aria-pressed={isSelected}
                          onClick={() => toggleCompare(r.id)}
                          className={`rounded-full border px-3.5 py-1.5 text-xs font-bold cursor-pointer ${
                            isSelected
                              ? "border-secondary bg-secondary-container text-on-secondary-container"
                              : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
                          }`}
                        >
                          {isSelected ? "Selected" : "Compare"}
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </section>
          )}
        </div>

        <aside className="hidden lg:block lg:col-span-4">
          <PersistentCartPanel
            isAuthenticated={isAuthenticated}
            cart={cart}
            defaultAddress={defaultAddress}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            previewing={previewing}
            onIncrementDish={onIncrementDish}
            onDecrementDish={onDecrementDish}
            onRemoveDish={onRemoveDish}
            onOpenCart={onOpenCart}
            onPreviewOrder={onPreviewOrder}
            onOpenAddressSetup={onOpenAddressSetup}
            onRequireAuth={onRequireAuth}
          />
        </aside>
      </div>
    </main>
  );
}
