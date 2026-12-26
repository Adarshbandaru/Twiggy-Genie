import type { OrderView, UserProfile } from "./types";

const DIET_LABELS: Record<UserProfile["diet"], string> = {
  veg: "Veg",
  jain: "Jain",
  eggetarian: "Eggetarian",
  nonveg: "Non-veg",
};

/**
 * Format the authenticated user's actual dietary & allergen profile without
 * fabricating claims (never claims nut-free unless peanut & tree_nut are excluded).
 */
export function formatProfileSummaryLabel(profile: UserProfile): string {
  const dietLabel = DIET_LABELS[profile.diet] ?? profile.diet;
  if (!profile.allergens || profile.allergens.length === 0) {
    return `Signed in · ${dietLabel} · No allergen exclusions set`;
  }
  const hasNutExclusion =
    profile.allergens.includes("peanut") && profile.allergens.includes("tree_nut");
  if (hasNutExclusion && profile.allergens.length === 2) {
    return `Signed in · ${dietLabel} · Nut-free exclusions (peanut, tree_nut)`;
  }
  return `Signed in · ${dietLabel} · Excluding ${profile.allergens.join(", ")}`;
}

/**
 * Compute authoritative monthly spending from the authenticated user's order snapshots.
 * Excludes CANCELLED orders and orders outside the reference month/year.
 */
export function calculateMonthlySpending(
  orders: OrderView[],
  now: Date = new Date(),
): { totalSpent: number; countedOrders: number } {
  const targetYear = now.getFullYear();
  const targetMonth = now.getMonth();
  let totalSpent = 0;
  let countedOrders = 0;

  for (const order of orders) {
    if (order.status === "CANCELLED") continue;
    if (!order.created_at) continue;
    const created = new Date(order.created_at);
    if (Number.isNaN(created.getTime())) continue;
    if (created.getFullYear() !== targetYear || created.getMonth() !== targetMonth) continue;
    const amount = Number(order.total_amount);
    if (!Number.isFinite(amount) || amount < 0) continue;
    totalSpent += amount;
    countedOrders += 1;
  }

  return {
    totalSpent: Number(totalSpent.toFixed(2)),
    countedOrders,
  };
}

export function formatBudgetSummary(
  budget: number | null,
  monthlySpent: number,
): {
  configuredBudget: number | null;
  remaining: number | null;
  overBy: number | null;
  progressPct: number | null;
} {
  if (budget === null || !Number.isFinite(budget) || budget <= 0) {
    return {
      configuredBudget: null,
      remaining: null,
      overBy: null,
      progressPct: null,
    };
  }
  const diff = Number((budget - monthlySpent).toFixed(2));
  return {
    configuredBudget: budget,
    remaining: diff >= 0 ? diff : 0,
    overBy: diff < 0 ? Math.abs(diff) : null,
    progressPct: Math.min(100, Math.round((monthlySpent / budget) * 100)),
  };
}
