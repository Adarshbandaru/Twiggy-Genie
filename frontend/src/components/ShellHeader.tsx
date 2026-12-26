import { useState } from "react";
import type { ThemeMode, ThemeOrigin } from "../theme";
import type { AppScreen } from "../types";
import { ThemeToggle } from "./ThemeToggle";
import { OdometerValue } from "./UiPrimitives";

interface ShellHeaderProps {
  isAuthenticated: boolean;
  activeScreen: AppScreen;
  city: string;
  userEmail: string;
  cartCount: number;
  passkeyEnrolled: boolean;
  theme: ThemeMode;
  onToggleTheme: (origin?: ThemeOrigin) => void;
  onNavigate: (screen: AppScreen) => void;
  onChangeGuestCity: (city: string) => void;
  onOpenAuth: () => void;
  onOpenMcpSetup: () => void;
  onOpenPreferences: () => void;
  onOpenAddressSetup: () => void;
  onEnrollPasskey: () => void;
  onRotateSession: () => void;
  onLogout: () => void;
}

const GUEST_CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];

export function ShellHeader({
  isAuthenticated,
  activeScreen,
  city,
  userEmail,
  cartCount,
  passkeyEnrolled,
  theme,
  onToggleTheme,
  onNavigate,
  onChangeGuestCity,
  onOpenAuth,
  onOpenMcpSetup,
  onOpenPreferences,
  onOpenAddressSetup,
  onEnrollPasskey,
  onRotateSession,
  onLogout,
}: ShellHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const initials = (userEmail || "U").slice(0, 2).toUpperCase();

  const navItems: { id: AppScreen; label: string }[] = isAuthenticated
    ? [
        { id: "explore", label: "Explore" },
        { id: "genie", label: "Genie" },
        { id: "history", label: "Orders" },
      ]
    : [
        { id: "explore", label: "Explore" },
        { id: "genie", label: "Genie" },
      ];

  return (
    <header className="sticky top-0 z-30 border-b border-outline-variant bg-surface/90 backdrop-blur-md">
      <div className="editorial-container flex h-16 items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-6">
          <button
            type="button"
            onClick={() => onNavigate("welcome")}
            className="flex items-center gap-2.5 font-headline text-2xl font-medium tracking-tight text-on-surface cursor-pointer whitespace-nowrap"
          >
            <span
              className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-accent-border bg-primary text-xs font-mono font-bold text-on-primary"
              aria-hidden="true"
            >
              T
            </span>
            <span>Twiggy Genie</span>
          </button>

          <nav aria-label="Primary" className="hidden items-center gap-1 md:flex">
            {navItems.map((item) => {
              const isActive =
                activeScreen === item.id ||
                (item.id === "explore" && activeScreen === "menu") ||
                (item.id === "genie" && activeScreen === "welcome");
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  className={`border-b-2 px-3 py-2 text-sm font-bold transition-colors cursor-pointer ${
                    isActive
                      ? "border-primary text-primary"
                      : "border-transparent text-on-surface-variant hover:border-accent-border hover:text-on-surface"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2 sm:gap-2.5">
          {isAuthenticated ? (
            <span className="hidden items-center gap-1 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1.5 text-xs font-bold text-on-surface lg:inline-flex">
              <span className="material-symbols-outlined text-[16px] text-accent-text" aria-hidden="true">
                location_on
              </span>
              {city}
            </span>
          ) : (
            <label htmlFor="guest-city-select" className="hidden lg:inline-flex items-center gap-1">
              <select
                id="guest-city-select"
                name="guest_city"
                aria-label="Browse city"
                value={city}
                onChange={(e) => onChangeGuestCity(e.target.value)}
                className="rounded-full border border-outline-variant bg-surface-container-low px-3 py-1.5 text-xs font-bold text-on-surface focus:border-primary focus:outline-none"
              >
                {GUEST_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
          )}

          <ThemeToggle theme={theme} onToggle={onToggleTheme} />

          <button
            type="button"
            onClick={() => onNavigate("genie")}
            className="hidden min-h-[40px] items-center gap-1.5 rounded-full border border-primary bg-primary px-4 py-1.5 text-xs font-bold text-on-primary hover:bg-primary-container transition-colors cursor-pointer sm:inline-flex"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">auto_awesome</span>
            Ask Genie
          </button>

          {isAuthenticated ? (
            <>
              <button
                type="button"
                onClick={() => onNavigate("cart")}
                className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer whitespace-nowrap"
              >
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  shopping_bag
                </span>
                <span className="hidden sm:inline">Cart</span>
                <span className="inline-flex min-w-[20px] h-[20px] items-center justify-center rounded-full bg-secondary px-1.5 font-mono text-[11px] font-medium text-on-secondary tabular-nums">
                  <OdometerValue value={cartCount} />
                </span>
              </button>

              <div className="relative">
                <button
                  type="button"
                  aria-label="Account menu"
                  aria-expanded={menuOpen}
                  onClick={() => setMenuOpen((v) => !v)}
                  className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-accent-border bg-primary text-xs font-bold text-on-primary hover:bg-primary-container transition-colors cursor-pointer"
                >
                  {initials}
                </button>

                {menuOpen && (
                  <div
                    role="menu"
                    className="tg-popover absolute right-0 mt-2 w-64 rounded-md border border-outline-variant bg-surface-container-lowest p-3 z-40"
                  >
                    <div className="border-b border-outline-variant pb-2 mb-2">
                      <p className="truncate text-xs font-bold text-on-surface">{userEmail}</p>
                      <p className="text-xs text-on-surface-variant">{city}</p>
                    </div>
                    <div className="flex flex-col gap-1">
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setMenuOpen(false);
                          onOpenMcpSetup();
                        }}
                        className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-primary hover:bg-surface-container cursor-pointer"
                      >
                        <span>Connect via MCP</span>
                        <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                          hub
                        </span>
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setMenuOpen(false);
                          onNavigate("history");
                        }}
                        className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                      >
                        <span>Order history</span>
                        <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                          receipt_long
                        </span>
                      </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onOpenPreferences();
                    }}
                    className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                  >
                    <span>Dietary preferences</span>
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      tune
                    </span>
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onOpenAddressSetup();
                    }}
                    className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                  >
                    <span>Delivery address</span>
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      location_on
                    </span>
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onEnrollPasskey();
                    }}
                    className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                  >
                    <span>{passkeyEnrolled ? "Passkey enrolled" : "Enroll passkey"}</span>
                    <span className="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">
                      passkey
                    </span>
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onRotateSession();
                    }}
                    className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                  >
                    <span>Rotate session</span>
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      refresh
                    </span>
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      onLogout();
                    }}
                    className="flex w-full items-center justify-between rounded px-2.5 py-2 text-left text-xs font-bold text-error hover:bg-error-container cursor-pointer"
                  >
                    <span>Sign out</span>
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      logout
                    </span>
                  </button>
                </div>
              </div>
            )}
          </div>
            </>
          ) : (
            <button
              type="button"
              onClick={onOpenAuth}
              className="rounded-full bg-primary px-4 py-2 text-xs font-bold text-on-primary hover:bg-primary-container cursor-pointer whitespace-nowrap"
            >
              Sign in / Join
            </button>
          )}
        </div>
      </div>

      {/* Mobile bottom-style tab strip inside header for compact screens */}
      <nav aria-label="Mobile" className="flex border-t border-outline-variant bg-surface-container-low md:hidden">
        {navItems.map((item) => {
          const isActive = activeScreen === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate(item.id)}
              className={`flex-1 py-2 text-xs font-bold transition-colors cursor-pointer ${
                isActive ? "bg-surface text-primary border-b-2 border-primary" : "text-on-surface-variant"
              }`}
            >
              {item.label}
            </button>
          );
        })}
      </nav>
    </header>
  );
}

interface BackHeaderProps {
  backLabel: string;
  onBack: () => void;
  theme: ThemeMode;
  onToggleTheme: (origin?: ThemeOrigin) => void;
  rightContent?: React.ReactNode;
}

export function BackHeader({ backLabel, onBack, theme, onToggleTheme, rightContent }: BackHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-outline-variant bg-surface">
      <div className="editorial-container flex h-16 items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full px-3 py-1.5 text-sm font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            arrow_back
          </span>
          <span>{backLabel}</span>
        </button>
        <div className="flex items-center gap-2">
          {rightContent}
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
        </div>
      </div>
    </header>
  );
}
