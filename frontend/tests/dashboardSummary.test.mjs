import assert from "node:assert/strict";
import test from "node:test";
import {
  calculateMonthlySpending,
  formatBudgetSummary,
  formatProfileSummaryLabel,
} from "../src/dashboardSummary.ts";

const REF_NOW = new Date("2026-12-26T12:00:00Z");

test("1. nut-free user (peanut + tree_nut) shows nut-free exclusions accurately", () => {
  const label = formatProfileSummaryLabel({
    diet: "veg",
    allergens: ["peanut", "tree_nut"],
    city: "Bengaluru",
    budget: 1500,
  });
  assert.match(label, /Veg/i);
  assert.match(label, /Nut-free exclusions/i);
});

test("2. user with different allergens displays exact excluded allergens (never claims nut-free)", () => {
  const label = formatProfileSummaryLabel({
    diet: "jain",
    allergens: ["dairy", "gluten"],
    city: "Mumbai",
    budget: 2000,
  });
  assert.match(label, /Jain/i);
  assert.match(label, /Excluding dairy, gluten/i);
  assert.doesNotMatch(label, /nut-free/i);
});

test("3. user with no allergen preferences states no exclusions set (never claims nut-free)", () => {
  const label = formatProfileSummaryLabel({
    diet: "nonveg",
    allergens: [],
    city: "Delhi",
    budget: null,
  });
  assert.match(label, /Non-veg/i);
  assert.match(label, /No allergen exclusions set/i);
  assert.doesNotMatch(label, /nut-free/i);
});

test("4 & 5. configured budget vs null budget without inventing fallback amounts", () => {
  const withBudget = formatBudgetSummary(2500, 405.15);
  assert.equal(withBudget.configuredBudget, 2500);
  assert.equal(withBudget.remaining, 2094.85);
  assert.equal(withBudget.overBy, null);
  assert.equal(withBudget.progressPct, 16);

  const overBudget = formatBudgetSummary(300, 405.15);
  assert.equal(overBudget.remaining, 0);
  assert.equal(overBudget.overBy, 105.15);
  assert.equal(overBudget.progressPct, 100);

  const noBudget = formatBudgetSummary(null, 405.15);
  assert.equal(noBudget.configuredBudget, null);
  assert.equal(noBudget.remaining, null);
  assert.equal(noBudget.progressPct, null);
});

test("6. user with no orders has exactly 0 spending and 0 counted orders", () => {
  const res = calculateMonthlySpending([], REF_NOW);
  assert.deepEqual(res, { totalSpent: 0, countedOrders: 0 });
});

test("7, 8 & 9. current-month orders summed, CANCELLED excluded, previous-month excluded", () => {
  const orders = [
    {
      order_id: "o-dec-1",
      restaurant_name: "Chaat Hub 1",
      status: "PLACED",
      total_amount: "405.15",
      eta_minutes: 30,
      created_at: "2026-12-26T10:00:00Z",
      transitions: [],
    },
    {
      order_id: "o-dec-2",
      restaurant_name: "Biryani Express",
      status: "DELIVERED",
      total_amount: "594.85",
      eta_minutes: 25,
      created_at: "2026-12-05T14:00:00Z",
      transitions: [],
    },
    {
      order_id: "o-dec-cancelled",
      restaurant_name: "Cancelled Kitchen",
      status: "CANCELLED",
      total_amount: "999.00",
      eta_minutes: 20,
      created_at: "2026-12-15T12:00:00Z",
      transitions: [],
    },
    {
      order_id: "o-nov-old",
      restaurant_name: "Last Month Kitchen",
      status: "DELIVERED",
      total_amount: "1200.00",
      eta_minutes: 30,
      created_at: "2026-11-28T18:00:00Z",
      transitions: [],
    },
  ];

  const decOnly = calculateMonthlySpending(orders, REF_NOW);
  assert.deepEqual(decOnly, { totalSpent: 1000, countedOrders: 2 });

  const cancelledOnly = calculateMonthlySpending([orders[2]], REF_NOW);
  assert.deepEqual(cancelledOnly, { totalSpent: 0, countedOrders: 0 });

  const prevMonthOnly = calculateMonthlySpending([orders[3]], REF_NOW);
  assert.deepEqual(prevMonthOnly, { totalSpent: 0, countedOrders: 0 });
});
