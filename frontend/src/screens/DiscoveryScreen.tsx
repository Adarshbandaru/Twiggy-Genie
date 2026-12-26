import { useMemo, useState } from "react";
import { FoodImage } from "../components/FoodImage";
import { pickCuisineImage, type RestaurantSummary, type UserProfile } from "../types";

interface DiscoveryScreenProps {
  profile: UserProfile;
  restaurants: RestaurantSummary[];
  loading: boolean;
  onRefresh: (filters: { cuisine?: string; maxPriceBand?: number }) => void;
  onSelectRestaurant: (restaurant: RestaurantSummary) => void;
  onAskGenieCompare: (prompt: string) => void;
}

type SortOption = "rating_desc" | "price_asc" | "price_desc" | "name_asc";

export function DiscoveryScreen({
  profile,
  restaurants,
  loading,
  onRefresh,
  onSelectRestaurant,
  onAskGenieCompare,
}: DiscoveryScreenProps) {
  const [selectedCuisine, setSelectedCuisine] = useState<string>("");
  const [priceBand, setPriceBand] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortBy, setSortBy] = useState<SortOption>("rating_desc");
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const cuisines = useMemo(() => {
    const uniq = new Set(restaurants.map((r) => r.cuisine));
    return Array.from(uniq).sort();
  }, [restaurants]);

  const displayedRestaurants = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = q
      ? restaurants.filter(
          (r) =>
            r.name.toLowerCase().includes(q) ||
            r.cuisine.toLowerCase().includes(q) ||
            r.id.toLowerCase().includes(q),
        )
      : restaurants;
    return [...filtered].sort((a, b) => {
      if (sortBy === "price_asc") return a.price_band - b.price_band || b.rating - a.rating;
      if (sortBy === "price_desc") return b.price_band - a.price_band || b.rating - a.rating;
      if (sortBy === "name_asc") return a.name.localeCompare(b.name);
      return b.rating - a.rating || a.name.localeCompare(b.name);
    });
  }, [restaurants, searchQuery, sortBy]);

  const compared = useMemo(
    () => restaurants.filter((r) => compareIds.includes(r.id)),
    [restaurants, compareIds],
  );

  function toggleCompare(id: string) {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 3 ? [...prev, id] : prev,
    );
  }

  function clearAllFilters() {
    setSearchQuery("");
    setSelectedCuisine("");
    setPriceBand(null);
    setSortBy("rating_desc");
    onRefresh({});
  }

  return (
    <main className="editorial-container py-8 space-y-8">
      <header className="space-y-2 border-b border-outline-variant pb-5">
        <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
          Live catalog · {profile.city}
        </p>
        <h1 className="font-display text-4xl font-medium text-on-surface">
          Explore kitchens in {profile.city}
        </h1>
        <p className="text-sm text-on-surface-variant">
          All descriptions are untrusted catalog text. Select up to 3 kitchens to compare side by side.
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
            type="search"
            aria-label="Search restaurants or cuisines"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by restaurant name, cuisine, or ID..."
            className="w-full rounded-full border border-outline-variant bg-surface-container-lowest py-2 pl-10 pr-4 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>
        <label className="inline-flex items-center gap-2 text-xs font-bold text-on-surface-variant">
          <span className="whitespace-nowrap">Sort by</span>
          <select
            aria-label="Sort restaurants"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortOption)}
            className="rounded-full border border-outline-variant bg-surface-container-lowest px-3.5 py-2 text-xs font-bold text-on-surface focus:border-primary focus:outline-none"
          >
            <option value="rating_desc">Rating (high to low)</option>
            <option value="price_asc">Price (low to high)</option>
            <option value="price_desc">Price (high to low)</option>
            <option value="name_asc">Name (A–Z)</option>
          </select>
        </label>
      </section>

      {/* Filter chip bar */}
      <section aria-label="Filters" className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          aria-pressed={priceBand === 2}
          onClick={() => {
            const next = priceBand === 2 ? null : 2;
            setPriceBand(next);
            onRefresh({ cuisine: selectedCuisine || undefined, maxPriceBand: next ?? undefined });
          }}
          className={`rounded-full border px-4 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
            priceBand === 2
              ? "border-primary bg-primary text-on-primary"
              : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
          }`}
        >
          Budget-friendly (₹–₹₹)
        </button>

        {selectedCuisine && (
          <button
            type="button"
            onClick={() => {
              setSelectedCuisine("");
              onRefresh({ maxPriceBand: priceBand ?? undefined });
            }}
            className="inline-flex items-center gap-1 rounded-full bg-secondary-container px-3.5 py-1.5 text-xs font-bold text-on-secondary-container cursor-pointer"
          >
            {selectedCuisine}
            <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
              close
            </span>
          </button>
        )}

        {cuisines.slice(0, 6).map((c) => {
          const active = selectedCuisine === c;
          if (active) return null;
          return (
            <button
              key={c}
              type="button"
              onClick={() => {
                setSelectedCuisine(c);
                onRefresh({ cuisine: c, maxPriceBand: priceBand ?? undefined });
              }}
              className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer"
            >
              {c}
            </button>
          );
        })}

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
                  <th className="py-2 pr-4">Price band</th>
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
                    <td className="py-2.5 pr-4 font-mono">{"₹".repeat(r.price_band)}</td>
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
      ) : displayedRestaurants.length === 0 ? (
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
          {displayedRestaurants.map((r, idx) => {
            const isSelected = compareIds.includes(r.id);
            return (
              <article
                key={r.id}
                className="tg-card flex flex-col overflow-hidden rounded-md border border-outline-variant bg-surface-container-lowest transition-colors hover:border-accent-border sm:flex-row"
              >
                <div className="aspect-[4/3] w-full shrink-0 bg-surface-container sm:aspect-auto sm:w-44">
                  <FoodImage
                    src={pickCuisineImage(`${r.cuisine} ${r.name}`, idx)}
                    alt={`${r.name} — ${r.cuisine}`}
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="flex flex-1 flex-col gap-2 p-4">
                  <div className="flex items-baseline justify-between gap-2">
                    <h3 className="font-headline text-2xl font-medium text-on-surface">{r.name}</h3>
                    <span className="font-mono text-xs text-accent-text tabular-nums">
                      {r.rating.toFixed(1)} ★
                    </span>
                  </div>
                  <p className="text-xs font-bold uppercase tracking-wide text-accent-text">
                    {r.cuisine} · {"₹".repeat(r.price_band)} · <span className="font-mono">{r.id}</span>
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
    </main>
  );
}
