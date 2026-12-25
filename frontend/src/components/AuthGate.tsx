import { FormEvent, useState } from "react";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS = ["veg", "jain", "eggetarian", "nonveg"] as const;
const ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];

export interface AuthSuccessPayload {
  userId: string;
  email: string;
  csrfToken: string;
  mcpToken: string;
  profile: {
    city: string;
    diet: "veg" | "jain" | "eggetarian" | "nonveg";
    allergens: string[];
    budget: number | null;
  };
}

function extractError(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const d = data as { detail?: { error?: { message?: string } } | string };
    if (typeof d.detail === "string") return d.detail;
    if (d.detail?.error?.message) return d.detail.error.message;
  }
  return fallback;
}

interface AuthGateProps {
  onAuthenticated: (payload: AuthSuccessPayload) => void;
}

export function AuthGate({ onAuthenticated }: AuthGateProps) {
  const [mode, setMode] = useState<"login" | "register">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [budget, setBudget] = useState(1500);
  const [allergens, setAllergens] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  function toggleAllergen(item: string) {
    setAllergens((prev) => (prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMsg("");
    setSubmitting(true);
    try {
      const endpoint = mode === "register" ? "/api/auth/register" : "/api/auth/login-browser";
      const body =
        mode === "register"
          ? { email: email.trim(), password, diet, allergens, city, budget: Number(budget) }
          : { email: email.trim(), password };

      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setErrorMsg(extractError(data, `Authentication failed (HTTP ${res.status})`));
        return;
      }

      const mcpToken = data.mcp_token as string;
      const prof = data.profile as AuthSuccessPayload["profile"];

      if (mode === "register") {
        await fetch("/api/addresses", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${mcpToken}`,
          },
          body: JSON.stringify({
            label: "Home",
            address_line: "100 MG Road",
            city: prof.city,
            lat: 12.9716,
            lng: 77.5946,
            is_default: true,
          }),
        });
      }

      onAuthenticated({
        userId: data.user_id as string,
        email: email.trim(),
        csrfToken: data.csrf_token as string,
        mcpToken,
        profile: prof,
      });
      setPassword("");
    } catch {
      setErrorMsg("Unable to reach authentication service. Check that the backend is running.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col">
      <header className="border-b border-outline-variant bg-surface">
        <div className="editorial-container flex h-16 items-center justify-between">
          <span className="font-headline text-2xl font-medium tracking-tight text-primary">
            Twiggy Genie
          </span>
          <span className="rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-xs font-bold text-on-surface-variant">
            Culinary concierge
          </span>
        </div>
      </header>

      <main className="editorial-container flex flex-1 items-center justify-center py-12">
        <div className="grid w-full max-w-4xl grid-cols-1 gap-8 md:grid-cols-12 md:items-center">
          <section className="md:col-span-6 space-y-4">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-secondary">
              Interactive session
            </p>
            <h1 className="font-display text-4xl md:text-5xl font-medium leading-tight tracking-tight text-on-surface">
              Your table, curated with care.
            </h1>
            <p className="text-base text-on-surface-variant leading-relaxed">
              Sign in with an interactive account to discover open kitchens, filter by dietary and allergen
              metadata, and approve orders above ₹2,000 using a real WebAuthn passkey.
            </p>
            <div className="overflow-hidden rounded border border-outline-variant">
              <img
                src="/images/burma_khow_suey.jpg"
                alt="Curated Burmese Khow Suey bowl"
                className="h-44 w-full object-cover"
              />
            </div>
          </section>

          <section className="md:col-span-6 rounded border border-outline-variant bg-surface-container-lowest p-6">
            <div className="mb-5 flex rounded-full border border-outline-variant bg-surface-container-low p-1">
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setErrorMsg("");
                }}
                className={`flex-1 rounded-full py-2 text-sm font-bold transition-colors cursor-pointer ${mode === "register" ? "bg-primary text-on-primary" : "text-on-surface-variant hover:text-on-surface"
                  }`}
              >
                Create account
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setErrorMsg("");
                }}
                className={`flex-1 rounded-full py-2 text-sm font-bold transition-colors cursor-pointer ${mode === "login" ? "bg-primary text-on-primary" : "text-on-surface-variant hover:text-on-surface"
                  }`}
              >
                Sign in
              </button>
            </div>

            {errorMsg && (
              <div
                role="alert"
                className="mb-4 rounded border border-error bg-error-container px-3 py-2 text-sm text-on-error-container"
              >
                {errorMsg}
              </div>
            )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <label htmlFor="auth-email" className="block space-y-1">
            <span className="text-xs font-bold text-on-surface">Email address</span>
            <input
              id="auth-email"
              name="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="diner@example.com"
              className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3 py-2 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </label>

          <label htmlFor="auth-password" className="block space-y-1">
            <span className="text-xs font-bold text-on-surface">
              Password {mode === "register" && <span className="font-normal text-on-surface-variant">(min 12 chars)</span>}
            </span>
            <input
              id="auth-password"
              name="password"
              type="password"
              required
              minLength={mode === "register" ? 12 : 1}
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3 py-2 text-sm text-on-surface focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </label>

          {mode === "register" && (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <label htmlFor="auth-city" className="block space-y-1">
                  <span className="text-xs font-bold text-on-surface">City</span>
                  <select
                    id="auth-city"
                    name="city"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-2 text-sm text-on-surface focus:border-primary focus:outline-none"
                  >
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>

                <label htmlFor="auth-diet" className="block space-y-1">
                  <span className="text-xs font-bold text-on-surface">Diet</span>
                  <select
                    id="auth-diet"
                    name="diet"
                    value={diet}
                    onChange={(e) => setDiet(e.target.value as typeof diet)}
                    className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-2 text-sm text-on-surface focus:border-primary focus:outline-none"
                  >
                    {DIETS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </label>

                <label htmlFor="auth-budget" className="block space-y-1">
                  <span className="text-xs font-bold text-on-surface">Budget (₹)</span>
                  <input
                    id="auth-budget"
                    name="budget"
                    type="number"
                    min={50}
                    step={50}
                    value={budget}
                    onChange={(e) => setBudget(Number(e.target.value))}
                    className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-2 font-mono text-sm text-on-surface tabular-nums focus:border-primary focus:outline-none"
                  />
                </label>
              </div>

              <div className="space-y-1.5">
                <span className="text-xs font-bold text-on-surface">Allergens to exclude</span>
                <div className="flex flex-wrap gap-1.5">
                  {ALLERGENS.map((a) => {
                    const active = allergens.includes(a);
                    return (
                      <button
                        key={a}
                        type="button"
                        aria-pressed={active}
                        onClick={() => toggleAllergen(a)}
                        className={`rounded-full px-3 py-1 text-xs font-bold transition-colors cursor-pointer border ${active
                          ? "border-secondary bg-secondary-container text-on-secondary-container"
                          : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:bg-surface-container"
                          }`}
                      >
                        {a}
                      </button>
                    );
                  })}
                </div>
              </div>
            </>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 transition-colors cursor-pointer"
          >
            {submitting
              ? "Authenticating..."
              : mode === "register"
                ? "Create account & continue"
                : "Sign in"}
          </button>
        </form>

        <p className="mt-4 text-xs text-on-surface-variant leading-relaxed">
          Protected by HttpOnly SameSite=Strict session cookies and CSRF tokens. MCP commerce tokens stay
          in memory and cannot mint browser sessions or approve high-value orders.
        </p>
      </section>
    </div>
      </main >
    </div >
  );
}
