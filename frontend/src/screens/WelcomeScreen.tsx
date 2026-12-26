import { FormEvent, useState } from "react";
import { FoodImage } from "../components/FoodImage";
import { pickCuisineImage, type RestaurantSummary, type UserProfile } from "../types";

interface WelcomeScreenProps {
  userEmail: string;
  profile: UserProfile;
  restaurants: RestaurantSummary[];
  loadingRestaurants: boolean;
  onAskGenie: (prompt: string) => void;
  onOpenExplore: () => void;
  onSelectRestaurant: (restaurant: RestaurantSummary) => void;
  onResumeGenie: () => void;
  hasConversation: boolean;
}

export function WelcomeScreen({
  userEmail,
  profile,
  restaurants,
  loadingRestaurants,
  onAskGenie,
  onOpenExplore,
  onSelectRestaurant,
  onResumeGenie,
  hasConversation,
}: WelcomeScreenProps) {
  const [prompt, setPrompt] = useState("");
  const displayName = userEmail.split("@")[0] || "guest";
  const featured = restaurants.slice(0, 3);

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
    <main className="editorial-container py-10 md:py-14 space-y-12">
      {/* Hero section — centered serif prompt + pill search + quick prompts */}
      <section className="mx-auto max-w-2xl text-center space-y-6">
        <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
          {profile.city} · {profile.diet}
          {profile.allergens.length > 0 ? ` · Excluding ${profile.allergens.join(", ")}` : ""}
        </p>
        <h1 className="font-display text-4xl md:text-5xl font-medium leading-tight tracking-tight text-on-surface text-balance">
          What are we craving tonight, {displayName}?
        </h1>
        <p className="text-base text-on-surface-variant">
          Describe a cuisine, budget, or dietary need in plain language. Every restriction is enforced
          server-side against live restaurant catalogs.
        </p>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <span
              className="material-symbols-outlined pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-on-surface-variant"
              aria-hidden="true"
            >
              search
            </span>
            <input
              id="welcome-prompt"
              name="prompt"
              type="search"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={`Find ${profile.diet} dinner in ${profile.city}...`}
              className="w-full rounded-full border border-outline-variant bg-surface-container-lowest py-3 pl-12 pr-4 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
          <button
            type="submit"
            disabled={!prompt.trim()}
            className="rounded-full bg-primary px-6 py-3 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 transition-colors cursor-pointer whitespace-nowrap"
          >
            Ask Genie
          </button>
        </form>

        <div className="flex flex-wrap justify-center gap-2">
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
