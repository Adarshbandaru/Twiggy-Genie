import assert from "node:assert/strict";
import test from "node:test";
import { applyThemeWithTransition, prefersReducedMotion } from "../src/theme.ts";
import { pushToast, shouldAutoDismissToast } from "../src/toastLogic.ts";

test("shouldAutoDismissToast keeps errors sticky and auto-dismisses non-errors", () => {
  assert.equal(shouldAutoDismissToast("error"), false);
  assert.equal(shouldAutoDismissToast("success"), true);
  assert.equal(shouldAutoDismissToast("warning"), true);
  assert.equal(shouldAutoDismissToast("info"), true);
});

test("pushToast caps queue length without mutating existing array", () => {
  const q0 = [];
  const q1 = pushToast(q0, { id: "1", tone: "info", message: "one" });
  const q2 = pushToast(q1, { id: "2", tone: "success", message: "two" });
  const q3 = pushToast(q2, { id: "3", tone: "warning", message: "three" });
  const q4 = pushToast(q3, { id: "4", tone: "error", message: "four" });
  assert.equal(q0.length, 0);
  assert.equal(q3.length, 3);
  assert.deepEqual(
    q4.map((t) => t.id),
    ["2", "3", "4"],
  );
});

test("prefersReducedMotion returns false when window is unavailable", () => {
  assert.equal(prefersReducedMotion(), false);
});

test("applyThemeWithTransition bypasses View Transition when reduced motion is enabled", () => {
  const origWindow = globalThis.window;
  const origDoc = globalThis.document;
  let transitionCalls = 0;
  const dataset = {};
  const style = { colorScheme: "", setProperty() {} };

  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: {
      matchMedia: () => ({ matches: true }),
      localStorage: { setItem() {} },
    },
  });
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    value: {
      documentElement: { dataset, style },
      startViewTransition(cb) {
        transitionCalls += 1;
        cb();
        return { finished: Promise.resolve() };
      },
    },
  });

  try {
    applyThemeWithTransition("dark", { x: 100, y: 24 });
    assert.equal(transitionCalls, 0);
    assert.equal(dataset.theme, "dark");
    assert.equal(style.colorScheme, "dark");
  } finally {
    if (origWindow === undefined) delete globalThis.window;
    else Object.defineProperty(globalThis, "window", { configurable: true, value: origWindow });
    if (origDoc === undefined) delete globalThis.document;
    else Object.defineProperty(globalThis, "document", { configurable: true, value: origDoc });
  }
});

test("applyThemeWithTransition uses View Transition when motion is allowed", () => {
  const origWindow = globalThis.window;
  const origDoc = globalThis.document;
  let transitionCalls = 0;
  const props = {};
  const dataset = {};
  const style = {
    colorScheme: "",
    setProperty(k, v) {
      props[k] = v;
    },
  };

  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: {
      matchMedia: () => ({ matches: false }),
      localStorage: { setItem() {} },
    },
  });
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    value: {
      documentElement: { dataset, style },
      startViewTransition(cb) {
        transitionCalls += 1;
        cb();
        return { finished: Promise.resolve() };
      },
    },
  });

  try {
    applyThemeWithTransition("light", { x: 420.4, y: 31.6 });
    assert.equal(transitionCalls, 1);
    assert.equal(dataset.theme, "light");
    assert.equal(props["--tg-theme-x"], "420px");
    assert.equal(props["--tg-theme-y"], "32px");
  } finally {
    if (origWindow === undefined) delete globalThis.window;
    else Object.defineProperty(globalThis, "window", { configurable: true, value: origWindow });
    if (origDoc === undefined) delete globalThis.document;
    else Object.defineProperty(globalThis, "document", { configurable: true, value: origDoc });
  }
});
