export type AppScreen =
  | "welcome"
  | "genie"
  | "explore"
  | "menu"
  | "cart"
  | "preview"
  | "approval"
  | "tracking"
  | "history";

export interface UserProfile {
  user_id?: string;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  city: string;
  budget: number | null;
}

export interface DeliveryAddress {
  id: string;
  user_id: string;
  label: string;
  address_line: string;
  city: string;
  lat: number;
  lng: number;
  is_default: boolean;
}

export interface RestaurantSummary {
  id: string;
  name: string;
  cuisine: string;
  city: string;
  rating: number;
  price_band: number;
  is_open: boolean;
  lat: number;
  lng: number;
  eta_minutes?: number;
  min_dish_price?: number;
  untrusted_description: string;
  data_trust?: string;
}

export interface ExcludedDishView {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  price: number;
  reasons: string[];
}

export interface MenuDish {
  id: string;
  restaurant_id: string;
  name: string;
  price: number;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  prep_minutes: number;
  rating: number;
  allergens: string[];
  allergens_verified: boolean;
  caveats: string[];
  name_trust?: string;
  data_trust?: string;
}

export interface MenuResponse {
  restaurant_id: string;
  restaurant_name: string;
  untrusted_description: string;
  city: string;
  is_open: boolean;
  applied_diet: string;
  applied_exclude_allergens: string[];
  allergens_verified: boolean;
  allergens_notice: string;
  count: number;
  dishes: MenuDish[];
  excluded_count?: number;
  excluded_dishes?: ExcludedDishView[];
}

export interface CartItemView {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: string;
  line_total: string;
  veg_type: string;
  allergens: string[];
  allergens_verified: boolean;
  caveats: string[];
}

export interface CartView {
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItemView[];
  subtotal: string;
  delivery_fee: string;
  platform_fee: string;
  tax_amount: string;
  total_amount: string;
  budget: number | null;
  within_budget: boolean;
  eta_minutes: number;
  requires_high_value_approval: boolean;
  allergens_verified: boolean;
  caveats: string[];
}

export interface OrderPreview {
  confirmation_id: string;
  confirmation_token: string;
  restaurant_id: string;
  restaurant_name: string;
  address: { label: string; address_line: string; city: string };
  cart_hash: string;
  subtotal: string;
  delivery_fee: string;
  platform_fee: string;
  tax_amount: string;
  total_amount: string;
  eta_minutes: number;
  requires_high_value_approval: boolean;
  expires_at: string;
  caveats: string[];
}

export interface HighValueReview {
  confirmation_id: string;
  restaurant_name: string;
  delivery_address: { label: string; address_line: string; city: string };
  items: CartItemView[];
  total_amount: string;
  cart_hash: string;
  allergens_notice: string;
  expires_at: string;
}

export interface OrderView {
  order_id: string;
  restaurant_id?: string;
  restaurant_name: string;
  status: string;
  created_at?: string;
  updated_at?: string;
  address?: { label: string; address_line: string; city: string };
  total_amount: string;
  subtotal?: string;
  delivery_fee?: string;
  platform_fee?: string;
  tax_amount?: string;
  eta_minutes: number;
  items?: {
    dish_id: string;
    dish_name: string;
    quantity: number;
    unit_price: string;
    line_total: string;
    veg_type: string;
    allergens: string[];
    allergens_verified: boolean;
    caveats: string[];
  }[];
  transitions: { from_status: string | null; to_status: string; occurred_at: string }[];
}

export interface OrderHistoryPage {
  orders: OrderView[];
  pagination: {
    limit: number;
    offset: number;
    count: number;
    total: number;
    has_more: boolean;
  };
}

export interface ToolEvent {
  tool: string;
  phase: "start" | "result";
  isError?: boolean;
  summary: string;
}

export interface ChatBubble {
  id: string;
  role: "user" | "assistant";
  text: string;
  tools?: ToolEvent[];
  preview?: OrderPreview;
}

export function formatInr(value: string | number): string {
  const num = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(num)) return `₹${value}`;
  return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function pickCuisineImage(cuisineOrName: string, index = 0): string {
  const key = cuisineOrName.toLowerCase();
  if (key.includes("khow") || key.includes("burm")) return "/images/burma_khow_suey.jpg";
  if (key.includes("bun") || key.includes("bao") || key.includes("dim sum")) return "/images/burma_truffle_buns.jpg";
  if (key.includes("salad") || key.includes("laphet") || key.includes("tea")) return "/images/burma_tea_salad.jpg";
  if (key.includes("pizza") || key.includes("italian") || key.includes("sourdough")) return "/images/sourdough_pizza.jpg";
  if (key.includes("south") || key.includes("dosa") || key.includes("idli")) return "/images/masala_dosa.jpg";
  if (key.includes("ramen") || key.includes("noodle") || key.includes("asian") || key.includes("japanese")) {
    return "/images/sesame_ramen.jpg";
  }
  const pool = [
    "/images/burma_khow_suey.jpg",
    "/images/sourdough_pizza.jpg",
    "/images/masala_dosa.jpg",
    "/images/sesame_ramen.jpg",
    "/images/burma_truffle_buns.jpg",
    "/images/burma_tea_salad.jpg",
  ];
  return pool[Math.abs(index) % pool.length];
}
