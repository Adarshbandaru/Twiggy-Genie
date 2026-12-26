import assert from "node:assert/strict";
import test from "node:test";
import { resolveInitialTheme, THEME_STORAGE_KEY } from "../src/theme.ts";

test("theme storage key is non-sensitive UI preference key", () => {
  assert.equal(THEME_STORAGE_KEY, "twiggy-theme");
});

test("explicit user preference overrides system preference", () => {
  assert.equal(resolveInitialTheme("light", true), "light");
  assert.equal(resolveInitialTheme("dark", false), "dark");
});

test("falls back to system preference when no valid preference is stored", () => {
  assert.equal(resolveInitialTheme(null, true), "dark");
  assert.equal(resolveInitialTheme(null, false), "light");
  assert.equal(resolveInitialTheme("sepia", true), "dark");
  assert.equal(resolveInitialTheme("", false), "light");
});
