import { FormEvent, useState } from "react";
import type { ThemeMode, ThemeOrigin } from "../theme";
import type { DeliveryAddress } from "../types";
import { FoodImage } from "./FoodImage";
import { ThemeToggle } from "./ThemeToggle";

export interface AuthSuccessPayload {
  userId: string;
  email: string;
  csrfToken: string;
  mcpToken: string;
  isNewAccount: boolean;
  defaultAddress: DeliveryAddress | null;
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
  theme: ThemeMode;
  onToggleTheme: (origin?: ThemeOrigin) => void;
  onAuthenticated: (payload: AuthSuccessPayload) => void;
  onContinueAsGuest?: () => void;
}

export function AuthGate({ theme, onToggleTheme, onAuthenticated, onContinueAsGuest }: AuthGateProps) {
  const [mode, setMode] = useState<"login" | "register">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMsg("");
    setSubmitting(true);
    try {
      const endpoint = mode === "register" ? "/api/auth/register" : "/api/auth/login-browser";
      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setErrorMsg(extractError(data, `Authentication failed (HTTP ${res.status})`));
        return;
      }

      const mcpToken = data.mcp_token as string;
      const prof = data.profile as AuthSuccessPayload["profile"];

      let defaultAddr: DeliveryAddress | null = null;
      if (mode === "login") {
        const listRes = await fetch("/api/addresses", {
          headers: { Authorization: `Bearer ${mcpToken}` },
        });
        if (listRes.ok) {
          const listData = (await listRes.json().catch(() => [])) as DeliveryAddress[];
          defaultAddr = listData.find((a) => a.is_default) ?? listData[0] ?? null;
        }
      }

      onAuthenticated({
        userId: data.user_id as string,
        email: email.trim(),
        csrfToken: data.csrf_token as string,
        mcpToken,
        isNewAccount: mode === "register",
        defaultAddress: defaultAddr,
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
        <div className="editorial-container flex h-16 items-center justify-between gap-3">
          <span className="font-headline text-2xl font-medium tracking-tight text-on-surface flex items-center gap-2">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-accent-border" aria-hidden="true" />
            Twiggy Genie
          </span>
          <div className="flex items-center gap-2.5">
            {onContinueAsGuest && (
              <button
                type="button"
                onClick={onContinueAsGuest}
                className="rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Browse as guest
              </button>
            )}
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
          </div>
        </div>
      </header>

      <main className="editorial-container flex flex-1 items-center justify-center py-10 md:py-14">
        <div className="grid w-full max-w-4xl grid-cols-1 gap-8 md:grid-cols-12 md:items-center">
          <section className="md:col-span-6 space-y-4">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
              {mode === "register" ? "Step 1 of 2 · Account creation" : "Welcome back"}
            </p>
            <h1 className="font-display text-4xl md:text-5xl font-medium leading-tight tracking-tight text-on-surface">
              Your table, curated with care.
            </h1>
            <p className="text-base text-on-surface-variant leading-relaxed">
              Create your account in seconds with just an email and password. Personalize dietary
              preferences or add a delivery address whenever you&apos;re ready.
            </p>
            <div className="tg-card overflow-hidden rounded-md border border-outline-variant">
              <FoodImage
                src="/images/burma_khow_suey.jpg"
                alt="Curated Burmese Khow Suey bowl"
                eager
                className="aspect-[4/3] w-full object-cover"
              />
            </div>
          </section>

          <section className="tg-card md:col-span-6 rounded-md border border-outline-variant bg-surface-container-lowest p-6">
            <div className="mb-5 flex rounded-full border border-outline-variant bg-surface-container-low p-1">
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setErrorMsg("");
                }}
                className={`flex-1 rounded-full py-2 text-sm font-bold transition-colors cursor-pointer ${
                  mode === "register"
                    ? "bg-primary text-on-primary"
                    : "text-on-surface-variant hover:text-on-surface"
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
                className={`flex-1 rounded-full py-2 text-sm font-bold transition-colors cursor-pointer ${
                  mode === "login"
                    ? "bg-primary text-on-primary"
                    : "text-on-surface-variant hover:text-on-surface"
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
                  Password{" "}
                  {mode === "register" && (
                    <span className="font-normal text-on-surface-variant">(min 12 chars)</span>
                  )}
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

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-full bg-primary py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-60 transition-colors cursor-pointer"
              >
                {submitting
                  ? "Authenticating..."
                  : mode === "register"
                    ? "Create account"
                    : "Sign in"}
              </button>
            </form>

            <p className="mt-4 text-xs text-on-surface-variant">
              {mode === "register" ? "Already have an account? " : "New to Twiggy Genie? "}
              <button
                type="button"
                onClick={() => {
                  setMode(mode === "register" ? "login" : "register");
                  setErrorMsg("");
                }}
                className="font-bold text-primary hover:underline cursor-pointer"
              >
                {mode === "register" ? "Sign in" : "Create account"}
              </button>
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
