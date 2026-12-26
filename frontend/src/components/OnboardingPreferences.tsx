import { FormEvent, useState } from "react";
import type { UserProfile } from "../types";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS: { value: UserProfile["diet"]; label: string }[] = [
  { value: "veg", label: "Vegetarian" },
  { value: "nonveg", label: "Non-vegetarian" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "jain", label: "Jain" },
];
const ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];

interface OnboardingPreferencesProps {
  profile: UserProfile;
  isOnboarding: boolean;
  saving: boolean;
  errorMsg: string;
  onSave: (next: {
    city: string;
    diet: UserProfile["diet"];
    allergens: string[];
    budget: number | null;
  }) => void;
  onSkipOrClose: () => void;
}

export function OnboardingPreferences({
  profile,
  isOnboarding,
  saving,
  errorMsg,
  onSave,
  onSkipOrClose,
}: OnboardingPreferencesProps) {
  const [city, setCity] = useState(profile.city);
  const [diet, setDiet] = useState<UserProfile["diet"]>(profile.diet);
  const [allergens, setAllergens] = useState<string[]>(profile.allergens);
  const [budgetInput, setBudgetInput] = useState(
    profile.budget !== null ? String(profile.budget) : "",
  );

  function toggleAllergen(item: string) {
    setAllergens((prev) => (prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]));
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = budgetInput.trim();
    const parsedBudget = trimmed ? Number(trimmed) : null;
    onSave({
      city,
      diet,
      allergens,
      budget: parsedBudget !== null && Number.isFinite(parsedBudget) ? Math.round(parsedBudget) : null,
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
      <form
        role="dialog"
        aria-modal="true"
        aria-labelledby="onboarding-prefs-title"
        onSubmit={handleSubmit}
        className="w-full max-w-lg rounded-md border border-outline-variant bg-surface-container-lowest p-6 space-y-5"
      >
        <header className="space-y-1 border-b border-outline-variant pb-3">
          <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
            {isOnboarding ? "Step 2 of 2 · Optional personalization" : "Profile preferences (optional)"}
          </p>
          <h2 id="onboarding-prefs-title" className="font-headline text-2xl font-medium text-on-surface">
            Personalize your dining experience
          </h2>
          <p className="text-sm text-on-surface-variant">
            {isOnboarding
              ? "Tailor city, dietary rules, allergen exclusions, and budget—or skip and browse kitchens right away."
              : "Changes apply immediately to restaurant menus, cart validation, and Genie recommendations."}
          </p>
        </header>

        {errorMsg && (
          <div
            role="alert"
            className="rounded border border-error bg-error-container px-3 py-2 text-xs text-on-error-container"
          >
            {errorMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label htmlFor="pref-city" className="block space-y-1">
            <span className="text-xs font-bold text-on-surface">City</span>
            <select
              id="pref-city"
              name="city"
              disabled={saving}
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3 py-2 text-sm text-on-surface focus:border-primary focus:outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>

          <label htmlFor="pref-budget" className="block space-y-1">
            <span className="text-xs font-bold text-on-surface">Default budget (₹, optional)</span>
            <input
              id="pref-budget"
              name="budget"
              type="number"
              min={50}
              step={50}
              disabled={saving}
              value={budgetInput}
              onChange={(e) => setBudgetInput(e.target.value)}
              placeholder="e.g. 1500"
              className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3 py-2 font-mono text-sm text-on-surface tabular-nums focus:border-primary focus:outline-none"
            />
          </label>
        </div>

        <fieldset className="space-y-1.5">
          <legend className="text-xs font-bold text-on-surface">Dietary preference</legend>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {DIETS.map((d) => {
              const active = diet === d.value;
              return (
                <button
                  key={d.value}
                  type="button"
                  aria-pressed={active}
                  disabled={saving}
                  onClick={() => setDiet(d.value)}
                  className={`rounded-full border px-3 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
                    active
                      ? "border-primary bg-primary text-on-primary"
                      : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
                  }`}
                >
                  {d.label}
                </button>
              );
            })}
          </div>
        </fieldset>

        <fieldset className="space-y-1.5">
          <legend className="text-xs font-bold text-on-surface">Allergens to exclude</legend>
          <div className="flex flex-wrap gap-1.5">
            {ALLERGENS.map((a) => {
              const active = allergens.includes(a);
              return (
                <button
                  key={a}
                  type="button"
                  aria-pressed={active}
                  disabled={saving}
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-3 py-1 text-xs font-bold transition-colors cursor-pointer ${
                    active
                      ? "border-secondary bg-secondary-container text-on-secondary-container"
                      : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:bg-surface-container"
                  }`}
                >
                  {a}
                </button>
              );
            })}
          </div>
        </fieldset>

        <div className="flex flex-col-reverse gap-2 border-t border-outline-variant pt-4 sm:flex-row sm:justify-between">
          <button
            type="button"
            disabled={saving}
            onClick={onSkipOrClose}
            className="rounded-full border border-outline-variant bg-surface-container-low px-5 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
          >
            {isOnboarding ? "Skip for now" : "Cancel"}
          </button>
          <button
            type="submit"
            disabled={saving}
            className="rounded-full bg-primary px-6 py-2 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 cursor-pointer"
          >
            {saving
              ? "Saving..."
              : isOnboarding
                ? "Save preferences & continue"
                : "Save preferences"}
          </button>
        </div>
      </form>
    </div>
  );
}
