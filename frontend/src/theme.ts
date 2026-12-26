export type ThemeMode = "light" | "dark";

export const THEME_STORAGE_KEY = "twiggy-theme";

export function resolveInitialTheme(
  stored: string | null,
  prefersDark: boolean,
): ThemeMode {
  if (stored === "light" || stored === "dark") return stored;
  return prefersDark ? "dark" : "light";
}

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function getActiveTheme(): ThemeMode {
  if (typeof document === "undefined") return "light";
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function applyTheme(mode: ThemeMode): void {
  if (typeof document !== "undefined") {
    document.documentElement.dataset.theme = mode;
    document.documentElement.style.colorScheme = mode;
  }
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    // Storage unavailable (private mode / restricted context); keep in-memory state.
  }
}

export interface ThemeOrigin {
  x: number;
  y: number;
}

type ViewTransitionDoc = Document & {
  startViewTransition?: (cb: () => void) => { finished: Promise<void> };
};

/**
 * Applies theme using an ink-spreading View Transition when supported and
 * reduced motion is NOT requested; otherwise switches instantaneously.
 */
export function applyThemeWithTransition(mode: ThemeMode, origin?: ThemeOrigin): void {
  if (typeof document === "undefined") {
    return;
  }
  const doc = document as ViewTransitionDoc;
  if (prefersReducedMotion() || typeof doc.startViewTransition !== "function") {
    applyTheme(mode);
    return;
  }

  if (origin) {
    document.documentElement.style.setProperty("--tg-theme-x", `${Math.round(origin.x)}px`);
    document.documentElement.style.setProperty("--tg-theme-y", `${Math.round(origin.y)}px`);
  }
  doc.startViewTransition(() => {
    applyTheme(mode);
  });
}
