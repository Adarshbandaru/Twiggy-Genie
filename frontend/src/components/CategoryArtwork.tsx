interface DietarySymbolProps {
  vegType: string;
}

/** Standard Indian veg (green dot), egg (amber triangle/dot), non-veg (red triangle) indicator. */
export function DietarySymbol({ vegType }: DietarySymbolProps) {
  const isVeg = vegType === "veg";
  const isEgg = vegType === "egg";
  const borderColor = isVeg
    ? "border-success"
    : isEgg
      ? "border-warning"
      : "border-error";
  const fillColor = isVeg ? "bg-success" : isEgg ? "bg-warning" : "bg-error";
  const title = isVeg ? "Vegetarian" : isEgg ? "Contains egg" : "Non-vegetarian";

  return (
    <span
      title={title}
      aria-label={title}
      className={`inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] border ${borderColor} bg-surface-container-lowest`}
    >
      <span className={`h-2 w-2 rounded-full ${fillColor}`} aria-hidden="true" />
    </span>
  );
}

interface DishCategoryBadgeProps {
  cuisineOrName?: string;
  spiceLevel?: number;
  prepMinutes?: number;
  rating?: number;
}

export function getPastelSurfaceClass(cuisineOrName: string): string {
  const q = cuisineOrName.toLowerCase();
  if (q.includes("biryani") || q.includes("north")) return "bg-warning-container/45";
  if (q.includes("south") || q.includes("dosa") || q.includes("healthy")) return "bg-success-container/50";
  if (q.includes("dessert") || q.includes("sweet")) return "bg-secondary-container/50";
  return "bg-surface-container";
}

export function MetaPills({ spiceLevel, prepMinutes, rating }: DishCategoryBadgeProps) {
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
      {typeof rating === "number" && (
        <span className="inline-flex items-center gap-0.5 rounded-full bg-success-container px-2 py-0.5 font-bold text-on-success-container">
          {rating.toFixed(1)} ★
        </span>
      )}
      {typeof prepMinutes === "number" && (
        <span className="rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 text-on-surface-variant">
          {prepMinutes} min
        </span>
      )}
      {typeof spiceLevel === "number" && (
        <span className="rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 text-on-surface-variant">
          {spiceLevel <= 1 ? "Mild" : spiceLevel <= 3 ? "Medium" : "Spicy"} ({spiceLevel}/5)
        </span>
      )}
    </div>
  );
}
