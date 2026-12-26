import { FormEvent, useState } from "react";
import { FoodImage } from "../components/FoodImage";
import {
  calculateMonthlySpending,
  formatBudgetSummary,
  formatProfileSummaryLabel,
} from "../dashboardSummary";
import {
  formatInr,
  pickCuisineImage,
  type OrderHistoryPage,
  type OrderView,
  type RestaurantSummary,
  type UserProfile,
} from "../types";

const ACTIVE_ORDER_STATUSES = new Set(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]);

interface WelcomeScreenProps {
  isAuthenticated: boolean;
  userEmail: string;
  profile: UserProfile;
  restaurants: RestaurantSummary[];
  loadingRestaurants: boolean;
  onAskGenie: (prompt: string) => void;
  onOpenExplore: () => void;
  onSelectRestaurant: (restaurant: RestaurantSummary) => void;
  onResumeGenie: () => void;
  onOpenPreferences: () => void;
  onRequireAuth: () => void;
  hasConversation: boolean;
  order: OrderView | null;
  orderHistory: OrderHistoryPage | null;
  loadingOrderHistory: boolean;
  orderHistoryError: string;
}

export function WelcomeScreen({
  isAuthenticated,
  userEmail,
  profile,
  restaurants,
  loadingRestaurants,
  onAskGenie,
  onOpenExplore,
  onSelectRestaurant,
  onResumeGenie,
  onOpenPreferences,
  onRequireAuth,
  hasConversation,
  order,
  orderHistory,
  loadingOrderHistory,
  orderHistoryError,
}: WelcomeScreenProps) {
  const [prompt, setPrompt] = useState("");
  const displayName = userEmail.split("@")[0] || "guest";
  const featured = restaurants.slice(0, 3);

  const historyOrders = orderHistory?.orders ?? [];
  const activeOrder =
    order ?? historyOrders.find((o) => ACTIVE_ORDER_STATUSES.has(o.status)) ?? null;
  const { totalSpent, countedOrders } = calculateMonthlySpending(historyOrders);
  const budgetSummary = formatBudgetSummary(profile.budget, totalSpent);
  const profileLabel = isAuthenticated
    ? formatProfileSummaryLabel(profile)
    : `Guest discovery · ${profile.city}`;

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const text = prompt.trim();
    if (!text) return;
    setPrompt("");
    onAskGenie(text);
  }

  const quickPrompts = [
    `Top ${profile.diet} dinner options under ₹${profile.budget ?? 1500}`,
    "Compare the top two open kitchens nearby",
    "Show me a quick meal under 30 min",
  ];

  return (
    <main className="editorial-container py-8 md:py-10 space-y-9">
      <section className="space-y-5">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary break-words">
            {profileLabel}
          </p>
          <h1 className="mt-2 font-display text-4xl leading-[1.05] font-medium text-on-surface md:text-5xl">
            {isAuthenticated ? `Good morning, ${displayName}` : `Eat well in ${profile.city}`}
          </h1>
          <p className="mt-2 text-sm text-on-surface-variant">
            Your live kitchen guide for {profile.city}. Every restriction is enforced server-side.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-2.5 sm:flex-row">
          <div className="tg-command-ring relative flex-1 rounded-full border border-outline-variant bg-surface-container-lowest transition-all">
            <span
              className="material-symbols-outlined pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-accent-text"
              aria-hidden="true"
            >
              auto_awesome
            </span>
            <input
              id="welcome-prompt"
              name="prompt"
              type="search"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={`Ask Genie for ${profile.diet} dishes in ${profile.city}...`}
              className="w-full rounded-full bg-transparent py-3.5 pl-12 pr-4 text-sm text-on-surface placeholder:text-on-surface-variant focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={!prompt.trim()}
            className="tg-btn-press rounded-full bg-primary px-7 py-3.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 transition-colors cursor-pointer whitespace-nowrap"
          >
            Ask Genie
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {quickPrompts.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => onAskGenie(q)}
              className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer"
            >
              {q}
            </button>
          ))}
        </div>
      </section>

      {isAuthenticated ? (
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <article className="relative overflow-hidden rounded-md bg-inverse-surface p-5 text-inverse-on-surface">
          <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent-border">Active order</p>
          {activeOrder ? (
            <>
              <h2 className="mt-3 font-headline text-2xl">{activeOrder.restaurant_name}</h2>
              <p className="mt-1 text-sm opacity-75">
                {activeOrder.status.replaceAll("_", " ").toLowerCase()} · {activeOrder.eta_minutes} min
              </p>
              <p className="mt-4 font-mono text-xs">{formatInr(activeOrder.total_amount)} paid</p>
            </>
          ) : (
            <p className="mt-3 text-sm text-inverse-on-surface/75">No active order. Your next confirmed order will appear here.</p>
          )}
        </article>

        <article className="rounded-md border border-outline-variant bg-surface-container-lowest p-5">
          <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent-text">Monthly dining spending</p>
          {loadingOrderHistory && !orderHistory ? (
            <p className="mt-3 text-sm text-on-surface-variant">Loading monthly spending...</p>
          ) : orderHistoryError && !orderHistory ? (
            <p className="mt-3 text-sm text-error">Spending unavailable right now.</p>
          ) : (
            <>
              <p className="mt-3 font-headline text-3xl text-on-surface tabular-nums">
                {formatInr(totalSpent)}
                {budgetSummary.configuredBudget !== null && (
                  <span className="text-base text-on-surface-variant">
                    {" "}of {formatInr(budgetSummary.configuredBudget)}
                  </span>
                )}
              </p>
              {budgetSummary.configuredBudget !== null && budgetSummary.progressPct !== null ? (
                <>
                  <div className="mt-4 h-2 overflow-hidden rounded-full bg-surface-container">
                    <div className="h-full rounded-full bg-primary" style={{ width: `${budgetSummary.progressPct}%` }} />
                  </div>
                  <p className="mt-2 text-xs text-on-surface-variant">
                    {budgetSummary.overBy !== null
                      ? `Over budget by ${formatInr(budgetSummary.overBy)}`
                      : `${formatInr(budgetSummary.remaining ?? 0)} remaining`}
                    {" · "}
                    {countedOrders} {countedOrders === 1 ? "order" : "orders"} this month
                  </p>
                </>
              ) : (
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-on-surface-variant">
                  <span>
                    No budget configured · {countedOrders} {countedOrders === 1 ? "order" : "orders"} this month
                  </span>
                  <button
                    type="button"
                    onClick={onOpenPreferences}
                    className="font-bold text-primary hover:underline cursor-pointer"
                  >
                    Set budget
                  </button>
                </div>
              )}
            </>
          )}
        </article>

        <article className="rounded-md border border-outline-variant bg-surface-container-lowest p-5">
          <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-accent-text">Your kitchen guide</p>
          <h2 className="mt-3 font-headline text-2xl text-on-surface">
            {featured[0]?.name ?? "Explore nearby kitchens"}
          </h2>
          <p className="mt-1 text-sm text-on-surface-variant">
            {featured[0] ? `${featured[0].cuisine} · ${featured[0].rating.toFixed(1)}★` : "Live kitchens in your city"}
          </p>
          {featured[0] && (
            <button type="button" onClick={() => onSelectRestaurant(featured[0])} className="mt-4 text-sm font-bold text-primary hover:underline cursor-pointer">
              Browse kitchen →
            </button>
          )}
        </article>
      </section>
      ) : (
        <section className="rounded-md border border-outline-variant bg-surface-container-low p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-headline text-xl text-on-surface">Ready to order with Genie?</p>
            <p className="text-sm text-on-surface-variant">
              Browse kitchens and menus freely, or sign in to save dietary preferences, manage your cart, and place orders.
            </p>
          </div>
          <button
            type="button"
            onClick={onRequireAuth}
            className="shrink-0 rounded-full bg-primary px-5 py-2 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
          >
            Sign in / Create account
          </button>
        </section>
      )}

      {/* Open kitchens in user's city */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-outline-variant pb-3">
          <h2 className="font-headline text-3xl font-medium text-on-surface">
            Open in {profile.city} tonight
          </h2>
          <button
            type="button"
            onClick={onOpenExplore}
            className="text-sm font-bold text-primary hover:underline cursor-pointer"
          >
            View all kitchens
          </button>
        </div>

        {loadingRestaurants ? (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="h-72 rounded border border-outline-variant bg-surface-container-low animate-pulse"
              />
            ))}
          </div>
        ) : featured.length === 0 ? (
          <div className="rounded border border-outline-variant bg-surface-container-low p-8 text-center text-sm text-on-surface-variant">
            No open kitchens returned for {profile.city}. Ask Genie or open Explore to search.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            {featured.map((r, idx) => (
              <button
                key={r.id}
                type="button"
                onClick={() => onSelectRestaurant(r)}
                className="tg-card group overflow-hidden rounded-md border border-outline-variant bg-surface-container-lowest text-left transition-colors hover:border-accent-border cursor-pointer flex flex-col"
              >
                <div className="aspect-[4/3] w-full overflow-hidden bg-surface-container">
                  <FoodImage
                    src={pickCuisineImage(`${r.cuisine} ${r.name}`, idx)}
                    alt={`${r.name} — ${r.cuisine}`}
                    eager={idx === 0}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                  />
                </div>
                <div className="flex flex-1 flex-col gap-2 p-4">
                  <div className="flex items-baseline justify-between gap-2">
                    <h3 className="font-headline text-2xl font-medium text-on-surface group-hover:text-primary">
                      {r.name}
                    </h3>
                    <span className="shrink-0 font-mono text-xs font-medium text-accent-text tabular-nums">
                      {r.rating.toFixed(1)} ★
                    </span>
                  </div>
                  <p className="text-xs font-bold uppercase tracking-wide text-accent-text">
                    {r.cuisine} · {"₹".repeat(r.price_band)}
                  </p>
                  <p className="line-clamp-2 text-sm text-on-surface-variant">
                    {r.untrusted_description}
                  </p>
                  <p className="mt-auto pt-2 font-mono text-[11px] text-on-surface-variant">
                    {r.id} · Catalog text (untrusted)
                  </p>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* Continue session band */}
      {hasConversation && (
        <section className="flex flex-col items-start justify-between gap-4 rounded border border-outline-variant bg-surface-container-low p-6 sm:flex-row sm:items-center">
          <div>
            <h2 className="font-headline text-2xl font-medium text-on-surface">
              Continue your last session
            </h2>
            <p className="text-sm text-on-surface-variant">
              Pick up your active Genie conversation and live cart without losing progress.
            </p>
          </div>
          <button
            type="button"
            onClick={onResumeGenie}
            className="rounded-full border border-outline-variant bg-surface-container-lowest px-5 py-2 text-sm font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer whitespace-nowrap"
          >
            Resume conversation
          </button>
        </section>
      )}
    </main>
  );
}
