import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { validateDeliveryAddressDraft, type DeliveryAddressDraft } from "./addressValidation";
import { AddressLocationPicker } from "./components/AddressLocationPicker";
import { AuthGate, type AuthSuccessPayload } from "./components/AuthGate";
import { McpSetupCard } from "./components/McpSetupCard";
import { OnboardingPreferences } from "./components/OnboardingPreferences";
import { MobileFloatingCartBar, PersistentCartPanel } from "./components/PersistentCartSidebar";
import { BackHeader, ShellHeader } from "./components/ShellHeader";
import { pushToast, ToastStack, type ToastItem, type ToastTone } from "./components/UiPrimitives";
import { callMcpTool } from "./mcpClient";
import { ActiveCartScreen } from "./screens/ActiveCartScreen";
import { DiscoveryScreen, type ExploreFilterParams } from "./screens/DiscoveryScreen";
import { GenieConversationScreen } from "./screens/GenieConversationScreen";
import { HighValueApprovalScreen } from "./screens/HighValueApprovalScreen";
import { OrderPreviewScreen } from "./screens/OrderPreviewScreen";
import { OrderTrackingScreen } from "./screens/OrderTrackingScreen";
import { OrderHistoryScreen } from "./screens/OrderHistoryScreen";
import { RestaurantMenuScreen } from "./screens/RestaurantMenuScreen";
import { WelcomeScreen } from "./screens/WelcomeScreen";
import {
  formatInr,
  type AppScreen,
  type CartView,
  type ChatBubble,
  type DeliveryAddress,
  type HighValueReview,
  type MenuDish,
  type MenuResponse,
  type OrderPreview,
  type OrderHistoryPage,
  type OrderView,
  type RestaurantSummary,
  type ToolEvent,
  type UserProfile,
} from "./types";
import {
  applyThemeWithTransition,
  getActiveTheme,
  type ThemeMode,
  type ThemeOrigin,
} from "./theme";
import { createPasskeyCredential, getPasskeyAssertion, isWebAuthnSupported } from "./webauthn";

function extractError(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const d = data as { detail?: { error?: { message?: string } } | string };
    if (typeof d.detail === "string") return d.detail;
    if (d.detail?.error?.message) return d.detail.error.message;
  }
  return fallback;
}

export function App() {
  // Theme preference (non-sensitive UI setting only; never contains auth tokens).
  const [theme, setTheme] = useState<ThemeMode>(() => getActiveTheme());

  function handleToggleTheme(origin?: ThemeOrigin) {
    const next: ThemeMode = theme === "dark" ? "light" : "dark";
    applyThemeWithTransition(next, origin);
    setTheme(next);
  }

  // Authentication state (strictly in-memory; never persisted to localStorage/sessionStorage/URLs)
  const [userId, setUserId] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState("");
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [bearerToken, setBearerToken] = useState<string | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [passkeyEnrolled, setPasskeyEnrolled] = useState(false);
  const [defaultAddress, setDefaultAddress] = useState<DeliveryAddress | null>(null);
  const [addressDraft, setAddressDraft] = useState<DeliveryAddressDraft>({
    label: "Home",
    addressLine: "",
    city: "Bengaluru",
    latInput: "",
    lngInput: "",
  });
  const [addressSetupOpen, setAddressSetupOpen] = useState(false);
  const [savingAddress, setSavingAddress] = useState(false);
  const [addressError, setAddressError] = useState("");
  const [prefsModalMode, setPrefsModalMode] = useState<"onboarding" | "edit" | null>(null);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [prefsError, setPrefsError] = useState("");
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [guestCity, setGuestCity] = useState("Bengaluru");
  const [mobileCartOpen, setMobileCartOpen] = useState(false);
  const [mcpSetupOpen, setMcpSetupOpen] = useState(false);

  // Navigation & toast queue state
  const [screen, setScreen] = useState<AppScreen>("welcome");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const setBanner = useCallback((next: { tone: ToastTone; message: string } | null) => {
    if (next === null) {
      setToasts([]);
      return;
    }
    const item: ToastItem = {
      id: `t-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      tone: next.tone,
      message: next.message,
    };
    setToasts((prev) => pushToast(prev, item));
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // Domain state backed by real MCP + REST APIs
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [loadingRestaurants, setLoadingRestaurants] = useState(false);
  const [menu, setMenu] = useState<MenuResponse | null>(null);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [cart, setCart] = useState<CartView | null>(null);
  const [loadingCart, setLoadingCart] = useState(false);
  const [mutatingDishId, setMutatingDishId] = useState<string | null>(null);
  const [clearingCart, setClearingCart] = useState(false);
  const [replaceConflict, setReplaceConflict] = useState<{ dishId: string; dishName: string } | null>(null);
  const cartBusyRef = useRef(false);

  const [messages, setMessages] = useState<ChatBubble[]>([]);
  const [streaming, setStreaming] = useState(false);

  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [hvReview, setHvReview] = useState<HighValueReview | null>(null);
  const [loadingReview, setLoadingReview] = useState(false);
  const [approvingHv, setApprovingHv] = useState(false);
  const [placingOrder, setPlacingOrder] = useState(false);

  const [order, setOrder] = useState<OrderView | null>(null);
  const [refreshingOrder, setRefreshingOrder] = useState(false);
  const [cancellingOrder, setCancellingOrder] = useState(false);
  const [orderHistory, setOrderHistory] = useState<OrderHistoryPage | null>(null);
  const [loadingOrderHistory, setLoadingOrderHistory] = useState(false);
  const [loadingMoreHistory, setLoadingMoreHistory] = useState(false);
  const [orderHistoryError, setOrderHistoryError] = useState("");
  const [orderDetail, setOrderDetail] = useState<OrderView | null>(null);
  const [loadingOrderDetail, setLoadingOrderDetail] = useState(false);
  const orderDetailReqRef = useRef(0);

  const showError = useCallback((err: unknown, fallback: string) => {
    setBanner({ tone: "error", message: err instanceof Error ? err.message : fallback });
  }, []);

  const loadRestaurants = useCallback(
    async (city: string, filters?: ExploreFilterParams) => {
      setLoadingRestaurants(true);
      try {
        const params = new URLSearchParams({ city, open_only: "true", limit: "30" });
        if (filters?.cuisine) params.set("cuisine", filters.cuisine);
        if (filters?.maxPriceBand !== undefined) params.set("max_price_band", String(filters.maxPriceBand));
        if (filters?.minRating !== undefined) params.set("min_rating", String(filters.minRating));
        if (filters?.maxEtaMinutes !== undefined) params.set("max_eta_minutes", String(filters.maxEtaMinutes));
        if (filters?.maxDishPrice !== undefined) params.set("max_dish_price", String(filters.maxDishPrice));
        if (filters?.spice) params.set("spice", filters.spice);
        if (filters?.q) params.set("q", filters.q);
        if (filters?.sortBy) params.set("sort_by", filters.sortBy);

        const res = await fetch(`/api/catalog/restaurants?${params.toString()}`, {
          credentials: "include",
        });
        const data = await res.json().catch(() => null);
        if (!res.ok || !data) {
          throw new Error(extractError(data, "Failed to load restaurants"));
        }
        setRestaurants((data.restaurants as RestaurantSummary[]) || []);
      } catch (err) {
        showError(err, "Failed to load restaurants");
      } finally {
        setLoadingRestaurants(false);
      }
    },
    [showError],
  );

  const loadLatestConversation = useCallback(async () => {
    try {
      const res = await fetch("/api/chat/conversations/latest", { credentials: "include" });
      if (!res.ok) return;
      const data = await res.json().catch(() => null);
      if (data && Array.isArray(data.messages)) {
        setMessages(data.messages as ChatBubble[]);
      }
    } catch {
      // Non-fatal: keep empty chat if history load fails
    }
  }, []);

  const refreshCart = useCallback(
    async (token: string) => {
      setLoadingCart(true);
      try {
        const res = await callMcpTool<CartView>(token, "view_cart");
        setCart(res);
      } catch (err) {
        showError(err, "Failed to load cart");
      } finally {
        setLoadingCart(false);
      }
    },
    [showError],
  );

  const activeCity = profile?.city ?? guestCity;

  useEffect(() => {
    void loadRestaurants(activeCity);
  }, [activeCity, loadRestaurants]);

  useEffect(() => {
    if (bearerToken && profile) {
      void refreshCart(bearerToken);
      void handleLoadOrderHistory();
      void loadLatestConversation();
    }
  }, [bearerToken, profile, refreshCart, loadLatestConversation]);

  useEffect(() => {
    if (screen === "history" && bearerToken) {
      void handleLoadOrderHistory();
    }
  }, [screen, bearerToken]);

  function handleAuthenticated(payload: AuthSuccessPayload) {
    setAuthModalOpen(false);
    setUserId(payload.userId);
    setUserEmail(payload.email);
    setProfile(payload.profile);
    setBearerToken(payload.mcpToken);
    setCsrfToken(payload.csrfToken);
    setDefaultAddress(payload.defaultAddress);
    setAddressDraft({
      label: "Home",
      addressLine: "",
      city: payload.profile.city,
      latInput: "",
      lngInput: "",
      coordSource: null,
    });
    setAddressSetupOpen(false);
    setAddressError("");
    setPrefsError("");
    setPrefsModalMode(payload.isNewAccount ? "onboarding" : null);
    setScreen("welcome");
    setBanner({
      tone: "success",
      message: payload.isNewAccount
        ? "Account created. Personalize your preferences or skip to explore."
        : "Interactive browser session active (HttpOnly cookie + CSRF).",
    });
  }

  async function handleSavePreferences(next: {
    city: string;
    diet: UserProfile["diet"];
    allergens: string[];
    budget: number | null;
  }) {
    if (!bearerToken) return;
    setPrefsError("");
    setSavingPrefs(true);
    try {
      const res = await fetch("/api/profile", {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${bearerToken}`,
        },
        body: JSON.stringify(next),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setPrefsError(extractError(data, `Could not save preferences (HTTP ${res.status})`));
        return;
      }
      const updated = data as UserProfile;
      setProfile(updated);
      setAddressDraft((prev) => ({
        ...prev,
        city: updated.city,
        latInput: prev.city === updated.city ? prev.latInput : "",
        lngInput: prev.city === updated.city ? prev.lngInput : "",
        coordSource: prev.city === updated.city ? prev.coordSource : null,
      }));
      setPrefsModalMode(null);
      setBanner({ tone: "success", message: "Preferences saved." });
    } catch {
      setPrefsError("Unable to reach profile service. Please retry.");
    } finally {
      setSavingPrefs(false);
    }
  }

  async function handleSaveAddressSetup(e: FormEvent) {
    e.preventDefault();
    if (!bearerToken) return;
    setAddressError("");
    const check = validateDeliveryAddressDraft(addressDraft);
    if (!check.valid) {
      setAddressError(check.error);
      return;
    }
    setSavingAddress(true);
    try {
      const res = await fetch("/api/addresses", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${bearerToken}`,
        },
        body: JSON.stringify({ ...check.value, is_default: true }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setAddressError(extractError(data, `Could not save delivery address (HTTP ${res.status})`));
        return;
      }
      setDefaultAddress(data as DeliveryAddress);
      setAddressSetupOpen(false);
      await refreshCart(bearerToken);
      setBanner({ tone: "success", message: "Default delivery address saved." });
    } catch {
      setAddressError("Unable to reach address service. Please retry.");
    } finally {
      setSavingAddress(false);
    }
  }

  async function handleEnrollPasskey() {
    if (!csrfToken || !userId) return;
    if (!isWebAuthnSupported()) {
      setBanner({
        tone: "error",
        message: "WebAuthn is not supported in this browser. Passkey registration cannot continue.",
      });
      return;
    }
    setBanner(null);
    try {
      const optRes = await fetch("/api/webauthn/register/options", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      });
      const optData = await optRes.json().catch(() => null);
      if (!optRes.ok || !optData) {
        setBanner({ tone: "error", message: extractError(optData, "Could not start passkey enrollment") });
        return;
      }
      const created = await createPasskeyCredential({
        challenge: optData.challenge,
        rpId: optData.rp_id,
        userId,
        userEmail,
      });
      const verRes = await fetch("/api/webauthn/register/verify", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({
          challenge: optData.challenge,
          credential_id: created.credential_id,
          public_key_pem: created.public_key_pem,
        }),
      });
      const verData = await verRes.json().catch(() => null);
      if (!verRes.ok) {
        setBanner({ tone: "error", message: extractError(verData, "Passkey verification failed") });
        return;
      }
      setPasskeyEnrolled(true);
      setBanner({ tone: "success", message: "Passkey enrolled for high-value (> ₹2,000) order approvals." });
    } catch (err) {
      showError(err, "Passkey registration cancelled or failed");
    }
  }

  async function handleRotateSession() {
    if (!csrfToken) return;
    try {
      const res = await fetch("/api/session/rotate", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setBanner({ tone: "error", message: extractError(data, "Session rotation failed") });
        return;
      }
      setCsrfToken(data.csrf_token as string);
      setBanner({ tone: "success", message: "Browser session and CSRF token rotated." });
    } catch (err) {
      showError(err, "Session rotation failed");
    }
  }

  async function handleLogout() {
    if (csrfToken) {
      await fetch("/api/session/logout", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      }).catch(() => undefined);
    }
    setUserId(null);
    setUserEmail("");
    setProfile(null);
    setBearerToken(null);
    setCsrfToken(null);
    setPasskeyEnrolled(false);
    setDefaultAddress(null);
    setAddressSetupOpen(false);
    setAddressError("");
    setPrefsModalMode(null);
    setPrefsError("");
    setRestaurants([]);
    setMenu(null);
    setCart(null);
    setMessages([]);
    setPreview(null);
    setHvReview(null);
    setReplaceConflict(null);
    setOrder(null);
    setOrderHistory(null);
    setOrderDetail(null);
    setOrderHistoryError("");
    orderDetailReqRef.current += 1;
    setMobileCartOpen(false);
    setMcpSetupOpen(false);
    setAuthModalOpen(false);
    setBanner(null);
    setScreen("welcome");
  }

  async function openRestaurantMenu(restaurant: RestaurantSummary) {
    setScreen("menu");
    setLoadingMenu(true);
    setBanner(null);
    try {
      const res = await fetch(`/api/catalog/restaurants/${encodeURIComponent(restaurant.id)}/menu`, {
        credentials: "include",
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        throw new Error(extractError(data, "Failed to load restaurant menu"));
      }
      setMenu(data as MenuResponse);
    } catch (err) {
      showError(err, "Failed to load restaurant menu");
    } finally {
      setLoadingMenu(false);
    }
  }

  function invalidatePreview() {
    setPreview(null);
    setHvReview(null);
  }

  async function handleAddDishById(dishId: string, dishName?: string) {
    if (!bearerToken || cartBusyRef.current) return;
    cartBusyRef.current = true;
    setMutatingDishId(dishId);
    setBanner(null);
    try {
      const updated = await callMcpTool<CartView>(bearerToken, "add_to_cart", {
        dish_id: dishId,
        quantity: 1,
      });
      setCart(updated);
      invalidatePreview();
      setBanner({ tone: "success", message: "Added to cart." });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not add dish to cart";
      if (msg.includes("RESTAURANT_MISMATCH") && cart?.restaurant_id) {
        setReplaceConflict({ dishId, dishName: dishName ?? dishId });
      } else {
        showError(err, "Could not add dish to cart");
      }
    } finally {
      cartBusyRef.current = false;
      setMutatingDishId(null);
    }
  }

  async function handleAddDish(dish: MenuDish) {
    await handleAddDishById(dish.id, dish.name);
  }

  async function handleSetDishQuantity(dishId: string, quantity: number) {
    if (!bearerToken || cartBusyRef.current) return;
    cartBusyRef.current = true;
    setMutatingDishId(dishId);
    setBanner(null);
    try {
      const res = await fetch(`/api/cart/items/${encodeURIComponent(dishId)}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${bearerToken}`,
        },
        body: JSON.stringify({ quantity }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setBanner({ tone: "error", message: extractError(data, "Could not update item quantity") });
        return;
      }
      setCart(data as CartView);
      invalidatePreview();
      setBanner({
        tone: "success",
        message: quantity === 0 ? "Item removed from cart." : "Cart updated.",
      });
    } catch (err) {
      showError(err, "Could not update item quantity");
    } finally {
      cartBusyRef.current = false;
      setMutatingDishId(null);
    }
  }

  async function handleRemoveDish(dishId: string) {
    if (!bearerToken || cartBusyRef.current) return;
    cartBusyRef.current = true;
    setMutatingDishId(dishId);
    setBanner(null);
    try {
      const res = await fetch(`/api/cart/items/${encodeURIComponent(dishId)}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${bearerToken}`,
        },
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setBanner({ tone: "error", message: extractError(data, "Could not remove item from cart") });
        return;
      }
      setCart(data as CartView);
      invalidatePreview();
      setBanner({ tone: "success", message: "Item removed from cart." });
    } catch (err) {
      showError(err, "Could not remove item from cart");
    } finally {
      cartBusyRef.current = false;
      setMutatingDishId(null);
    }
  }

  async function handleClearCart() {
    if (!bearerToken || cartBusyRef.current) return;
    cartBusyRef.current = true;
    setClearingCart(true);
    setBanner(null);
    try {
      const res = await fetch("/api/cart", {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${bearerToken}`,
        },
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setBanner({ tone: "error", message: extractError(data, "Could not clear cart") });
        return;
      }
      setCart(data as CartView);
      invalidatePreview();
      setBanner({ tone: "info", message: "Cart cleared." });
    } catch (err) {
      showError(err, "Could not clear cart");
    } finally {
      cartBusyRef.current = false;
      setClearingCart(false);
    }
  }

  async function handleConfirmReplaceConflict() {
    if (!bearerToken || !replaceConflict || cartBusyRef.current) return;
    const pending = replaceConflict;
    cartBusyRef.current = true;
    setClearingCart(true);
    setMutatingDishId(pending.dishId);
    setBanner(null);
    try {
      const clearRes = await fetch("/api/cart", {
        method: "DELETE",
        headers: { Authorization: `Bearer ${bearerToken}` },
      });
      if (!clearRes.ok) {
        const errData = await clearRes.json().catch(() => null);
        setBanner({ tone: "error", message: extractError(errData, "Could not clear previous cart") });
        return;
      }
      const updated = await callMcpTool<CartView>(bearerToken, "add_to_cart", {
        dish_id: pending.dishId,
        quantity: 1,
      });
      setCart(updated);
      invalidatePreview();
      setReplaceConflict(null);
      setBanner({ tone: "success", message: `Cart replaced. Added ${pending.dishName}.` });
    } catch (err) {
      showError(err, "Could not replace cart");
    } finally {
      cartBusyRef.current = false;
      setClearingCart(false);
      setMutatingDishId(null);
    }
  }

  async function handleSendChat(text: string) {
    if (!bearerToken || streaming) return;
    setScreen("genie");
    setBanner(null);
    const history = messages.map((m) => ({ role: m.role, content: m.text }));
    const userBubble: ChatBubble = { id: `u-${Date.now()}`, role: "user", text };
    const assistantId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, userBubble, { id: assistantId, role: "assistant", text: "", tools: [] }]);
    setStreaming(true);

    try {
      const res = await fetch("/api/chat/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${bearerToken}`,
        },
        body: JSON.stringify({ message: text, history }),
      });
      if (!res.ok || !res.body) {
        setBanner({ tone: "error", message: `Chat request failed (HTTP ${res.status})` });
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const parts = buf.split("\n\n");
        buf = parts.pop() ?? "";
        for (const chunk of parts) {
          let eventType = "message";
          let dataRaw = "";
          for (const line of chunk.split("\n")) {
            if (line.startsWith("event:")) eventType = line.slice(6).trim();
            if (line.startsWith("data:")) dataRaw += line.slice(5).trim();
          }
          if (!dataRaw) continue;
          const payload = JSON.parse(dataRaw) as Record<string, unknown>;
          if (eventType === "token" && typeof payload.text === "string") {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, text: m.text + payload.text } : m)),
            );
          } else if (eventType === "tool_start") {
            const ev: ToolEvent = {
              tool: String(payload.tool),
              phase: "start",
              summary: JSON.stringify(payload.args ?? {}),
            };
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, tools: [...(m.tools ?? []), ev] } : m)),
            );
          } else if (eventType === "tool_result") {
            const ev: ToolEvent = {
              tool: String(payload.tool),
              phase: "result",
              isError: Boolean(payload.is_error),
              summary: String(payload.summary ?? "done"),
            };
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, tools: [...(m.tools ?? []), ev] } : m)),
            );
          } else if (eventType === "cart_update") {
            setCart(payload as unknown as CartView);
            invalidatePreview();
          } else if (eventType === "preview" || eventType === "order_preview") {
            const nextPreview = payload as unknown as OrderPreview;
            setPreview(nextPreview);
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, preview: nextPreview } : m)),
            );
          } else if (eventType === "order_update" || eventType === "order_placed") {
            setOrder(payload as unknown as OrderView);
            setPreview(null);
            setCart(null);
            setScreen("tracking");
          } else if (eventType === "error") {
            setBanner({ tone: "error", message: String(payload.message ?? "Genie error") });
          }
        }
      }
      await refreshCart(bearerToken);
    } catch (err) {
      showError(err, "Streaming connection failed");
    } finally {
      setStreaming(false);
    }
  }

  async function handleResetConversation() {
    setMessages([]);
    if (!csrfToken) return;
    await fetch("/api/chat/conversations/reset", {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-Token": csrfToken },
    }).catch(() => undefined);
  }

  async function handleConfirmInlinePreview(target: OrderPreview) {
    if (!bearerToken) return;
    if (target.requires_high_value_approval) {
      setPreview(target);
      await openHighValueApproval(target);
      return;
    }
    setPlacingOrder(true);
    setBanner(null);
    try {
      const placed = await callMcpTool<OrderView>(bearerToken, "place_order", {
        confirmation_token: target.confirmation_token,
        idempotency_key: `ui-${target.confirmation_id}`,
      });
      setOrder(placed);
      setPreview(null);
      setCart(null);
      setMessages((prev) => prev.map((m) => (m.preview?.confirmation_id === target.confirmation_id ? { ...m, preview: undefined } : m)));
      setScreen("tracking");
      void handleLoadOrderHistory();
      setBanner({ tone: "success", message: "Order placed and confirmed by server." });
    } catch (err) {
      showError(err, "Order placement failed");
    } finally {
      setPlacingOrder(false);
    }
  }

  function handleDismissInlinePreview(bubbleId: string) {
    setMessages((prev) => prev.map((m) => (m.id === bubbleId ? { ...m, preview: undefined } : m)));
    setPreview(null);
  }

  async function handlePreviewOrder() {
    if (!bearerToken) return;
    if (!defaultAddress) {
      setBanner({
        tone: "error",
        message: "Complete your delivery address and coordinates before previewing your order.",
      });
      setAddressError("");
      setAddressSetupOpen(true);
      return;
    }
    setPreviewing(true);
    setBanner(null);
    try {
      const p = await callMcpTool<OrderPreview>(bearerToken, "preview_order");
      setPreview(p);
      setHvReview(null);
      setScreen("preview");
    } catch (err) {
      showError(err, "Could not generate order preview");
    } finally {
      setPreviewing(false);
    }
  }

  async function handlePlaceStandardOrder() {
    if (!bearerToken || !preview) return;
    setPlacingOrder(true);
    setBanner(null);
    try {
      const placed = await callMcpTool<OrderView>(bearerToken, "place_order", {
        confirmation_token: preview.confirmation_token,
        idempotency_key: `ui-${preview.confirmation_id}`,
      });
      setOrder(placed);
      setPreview(null);
      setCart(null);
      setScreen("tracking");
      void handleLoadOrderHistory();
      setBanner({ tone: "success", message: "Order placed and confirmed by server." });
    } catch (err) {
      showError(err, "Order placement failed");
    } finally {
      setPlacingOrder(false);
    }
  }

  async function openHighValueApproval(overridePreview?: OrderPreview) {
    const target = overridePreview ?? preview;
    if (!target) return;
    setScreen("approval");
    setLoadingReview(true);
    setBanner(null);
    try {
      const res = await fetch(`/api/orders/confirmations/${target.confirmation_id}/review`, {
        credentials: "include",
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data) {
        setBanner({ tone: "error", message: extractError(data, "Could not load immutable review snapshot") });
        return;
      }
      setHvReview(data as HighValueReview);
    } catch (err) {
      showError(err, "Failed to load high-value review");
    } finally {
      setLoadingReview(false);
    }
  }

  async function handleApproveAndPlaceHighValue() {
    if (!preview || !hvReview || !csrfToken || !bearerToken) return;
    if (!isWebAuthnSupported()) {
      setBanner({
        tone: "error",
        message: "WebAuthn is not supported in this browser. High-value approval cannot proceed.",
      });
      return;
    }
    setApprovingHv(true);
    setBanner(null);
    try {
      // 1. Single-use review nonce
      const nonceRes = await fetch(`/api/orders/confirmations/${preview.confirmation_id}/review-nonce`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      });
      const nonceData = await nonceRes.json().catch(() => null);
      if (!nonceRes.ok || !nonceData) {
        setBanner({ tone: "error", message: extractError(nonceData, "Could not issue review nonce") });
        return;
      }

      // 2. Fresh server-side WebAuthn challenge bound to confirmation_id
      const optRes = await fetch("/api/webauthn/approval/options", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({ confirmation_id: preview.confirmation_id }),
      });
      const optData = await optRes.json().catch(() => null);
      if (!optRes.ok || !optData) {
        setBanner({ tone: "error", message: extractError(optData, "Could not issue WebAuthn challenge") });
        return;
      }

      // 3. Real browser passkey ceremony (userVerification: "required")
      const assertion = await getPasskeyAssertion({
        challenge: optData.challenge,
        rpId: optData.rp_id,
      });

      // 4. Server verifies WebAuthn signature, flags, origin, RP ID, cart hash, and exact total
      const appRes = await fetch("/api/orders/high-value-approval", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({
          confirmation_token: preview.confirmation_token,
          human_approval_nonce: nonceData.human_approval_nonce,
          acknowledged_total: hvReview.total_amount,
          acknowledged_cart_hash: hvReview.cart_hash,
          webauthn_assertion: assertion,
        }),
      });
      const appData = await appRes.json().catch(() => null);
      if (!appRes.ok || !appData) {
        setBanner({ tone: "error", message: extractError(appData, "High-value approval rejected") });
        return;
      }

      // 5. Commit order via MCP place_order with single-use approval token
      const placed = await callMcpTool<OrderView>(bearerToken, "place_order", {
        confirmation_token: preview.confirmation_token,
        idempotency_key: `hv-${preview.confirmation_id}`,
        high_value_approval_token: appData.high_value_approval_token,
      });
      setOrder(placed);
      setPreview(null);
      setHvReview(null);
      setCart(null);
      setScreen("tracking");
      void handleLoadOrderHistory();
      setBanner({ tone: "success", message: "High-value order approved via WebAuthn and placed." });
    } catch (err) {
      showError(err, "High-value approval cancelled or failed");
    } finally {
      setApprovingHv(false);
    }
  }

  async function handleLoadOrderHistory() {
    setLoadingOrderHistory(true);
    setOrderHistoryError("");
    try {
      const res = await fetch("/api/orders?limit=20&offset=0", { credentials: "same-origin" });
      const data = await res.json();
      if (!res.ok) throw new Error(extractError(data, "Could not load order history"));
      setOrderHistory(data as OrderHistoryPage);
    } catch (err) {
      setOrderHistoryError(err instanceof Error ? err.message : "Could not load order history");
    } finally {
      setLoadingOrderHistory(false);
    }
  }

  async function handleLoadMoreHistory() {
    if (!orderHistory?.pagination.has_more || loadingMoreHistory) return;
    setLoadingMoreHistory(true);
    try {
      const nextOffset = orderHistory.pagination.offset + orderHistory.pagination.count;
      const res = await fetch(`/api/orders?limit=20&offset=${nextOffset}`, { credentials: "same-origin" });
      const data = await res.json();
      if (!res.ok) throw new Error(extractError(data, "Could not load more orders"));
      const page = data as OrderHistoryPage;
      setOrderHistory({
        orders: [...orderHistory.orders, ...page.orders],
        pagination: page.pagination,
      });
    } catch (err) {
      setOrderHistoryError(err instanceof Error ? err.message : "Could not load more orders");
    } finally {
      setLoadingMoreHistory(false);
    }
  }

  async function handleOpenOrderDetails(orderId: string) {
    const reqId = ++orderDetailReqRef.current;
    setLoadingOrderDetail(true);
    setOrderDetail(null);
    try {
      const res = await fetch(`/api/orders/${orderId}`, { credentials: "same-origin" });
      const data = await res.json();
      if (reqId !== orderDetailReqRef.current) return;
      if (!res.ok) throw new Error(extractError(data, "Could not load order details"));
      setOrderDetail(data as OrderView);
    } catch (err) {
      if (reqId !== orderDetailReqRef.current) return;
      setOrderHistoryError(err instanceof Error ? err.message : "Could not load order details");
    } finally {
      if (reqId === orderDetailReqRef.current) {
        setLoadingOrderDetail(false);
      }
    }
  }

  async function handleTrackHistoryOrder(orderId: string) {
    if (!bearerToken) return;
    try {
      const tracked = await callMcpTool<OrderView>(bearerToken, "track_order", { order_id: orderId });
      setOrder(tracked);
      setScreen("tracking");
    } catch (err) {
      showError(err, "Could not open order tracking");
    }
  }

  async function handleRefreshOrder() {
    if (!bearerToken || !order) return;
    setRefreshingOrder(true);
    try {
      const updated = await callMcpTool<OrderView>(bearerToken, "track_order", { order_id: order.order_id });
      setOrder(updated);
    } catch (err) {
      showError(err, "Could not refresh order status");
    } finally {
      setRefreshingOrder(false);
    }
  }

  async function handleCancelOrder() {
    if (!bearerToken || !order) return;
    setCancellingOrder(true);
    setBanner(null);
    try {
      await callMcpTool(bearerToken, "cancel_order", {
        order_id: order.order_id,
        reason: "Cancelled by user in tracking screen",
      });
      const updated = await callMcpTool<OrderView>(bearerToken, "track_order", { order_id: order.order_id });
      setOrder(updated);
      void handleLoadOrderHistory();
      setBanner({ tone: "info", message: "Order cancelled." });
    } catch (err) {
      showError(err, "Order could not be cancelled");
    } finally {
      setCancellingOrder(false);
    }
  }

  const isAuthenticated = Boolean(bearerToken && profile);
  const effectiveProfile: UserProfile = profile ?? {
    city: guestCity,
    diet: "nonveg",
    allergens: [],
    budget: null,
  };

  if (authModalOpen) {
    return (
      <AuthGate
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onAuthenticated={handleAuthenticated}
        onContinueAsGuest={() => setAuthModalOpen(false)}
      />
    );
  }

  const cartCount = (cart?.items ?? []).reduce((acc, item) => acc + item.quantity, 0);
  const useMinimalHeader =
    screen === "menu" || screen === "cart" || screen === "preview" || screen === "approval";

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col">
      {useMinimalHeader ? (
        <BackHeader
          theme={theme}
          onToggleTheme={handleToggleTheme}
          backLabel={
            screen === "menu"
              ? "Back to Explore"
              : screen === "cart"
                ? menu
                  ? `Back to ${menu.restaurant_name}`
                  : "Back to Explore"
                : screen === "preview"
                  ? "Back to cart"
                  : "Back to preview"
          }
          onBack={() =>
            setScreen(
              screen === "menu"
                ? "explore"
                : screen === "cart"
                  ? menu
                    ? "menu"
                    : "explore"
                  : screen === "preview"
                    ? "cart"
                    : "preview",
            )
          }
          rightContent={
            screen === "menu" ? (
              <button
                type="button"
                onClick={() => setScreen("cart")}
                className="inline-flex items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  shopping_bag
                </span>
                Cart · {cartCount} · {formatInr(cart?.total_amount ?? 0)}
              </button>
            ) : undefined
          }
        />
      ) : (
        <ShellHeader
          isAuthenticated={isAuthenticated}
          theme={theme}
          onToggleTheme={handleToggleTheme}
          activeScreen={screen}
          city={effectiveProfile.city}
          userEmail={userEmail}
          cartCount={cartCount}
          passkeyEnrolled={passkeyEnrolled}
          onNavigate={(next) => {
            setBanner(null);
            setScreen(next);
          }}
          onChangeGuestCity={(nextCity) => setGuestCity(nextCity)}
          onOpenAuth={() => setAuthModalOpen(true)}
          onOpenMcpSetup={() => setMcpSetupOpen(true)}
          onOpenPreferences={() => {
            setPrefsError("");
            setPrefsModalMode("edit");
          }}
          onOpenAddressSetup={() => {
            setAddressError("");
            setAddressDraft((prev) => ({
              ...prev,
              city: effectiveProfile.city,
            }));
            setAddressSetupOpen(true);
          }}
          onEnrollPasskey={() => void handleEnrollPasskey()}
          onRotateSession={() => void handleRotateSession()}
          onLogout={() => void handleLogout()}
        />
      )}

      <div key={screen} className="tg-screen-enter flex-1 pb-16 lg:pb-0">
        {screen === "welcome" && (
          <WelcomeScreen
            isAuthenticated={isAuthenticated}
            userEmail={userEmail}
            profile={effectiveProfile}
            restaurants={restaurants}
            loadingRestaurants={loadingRestaurants}
            hasConversation={messages.length > 0}
            onAskGenie={(p) => {
              if (!isAuthenticated) {
                setAuthModalOpen(true);
                return;
              }
              void handleSendChat(p);
            }}
            onOpenExplore={() => setScreen("explore")}
            onSelectRestaurant={(r) => void openRestaurantMenu(r)}
            onResumeGenie={() => setScreen("genie")}
            onOpenPreferences={() => {
              setPrefsError("");
              setPrefsModalMode("edit");
            }}
            onRequireAuth={() => setAuthModalOpen(true)}
            order={order}
            orderHistory={orderHistory}
            loadingOrderHistory={loadingOrderHistory}
            orderHistoryError={orderHistoryError}
          />
        )}

        {screen === "genie" && (
          <GenieConversationScreen
            isAuthenticated={isAuthenticated}
            profile={effectiveProfile}
            messages={messages}
            streaming={streaming}
            cart={cart}
            defaultAddress={defaultAddress}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            previewing={previewing}
            placingOrder={placingOrder}
            onSendMessage={(t) => void handleSendChat(t)}
            onNewConversation={() => void handleResetConversation()}
            onOpenExplore={() => setScreen("explore")}
            onOpenCart={() => setScreen("cart")}
            onPreviewOrder={() => void handlePreviewOrder()}
            onConfirmInlinePreview={(p) => void handleConfirmInlinePreview(p)}
            onDismissInlinePreview={handleDismissInlinePreview}
            onIncrementDish={(id) => void handleAddDishById(id)}
            onDecrementDish={(id, qty) => void handleSetDishQuantity(id, Math.max(0, qty - 1))}
            onRemoveDish={(id) => void handleRemoveDish(id)}
            onOpenAddressSetup={() => {
              setAddressError("");
              setAddressSetupOpen(true);
            }}
            onRequireAuth={() => setAuthModalOpen(true)}
          />
        )}

        {screen === "explore" && (
          <DiscoveryScreen
            isAuthenticated={isAuthenticated}
            profile={effectiveProfile}
            restaurants={restaurants}
            loading={loadingRestaurants}
            cart={cart}
            defaultAddress={defaultAddress}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            previewing={previewing}
            onRefresh={(filters) => void loadRestaurants(effectiveProfile.city, filters)}
            onSelectRestaurant={(r) => void openRestaurantMenu(r)}
            onAskGenieCompare={(p) => void handleSendChat(p)}
            onIncrementDish={(id) => void handleAddDishById(id)}
            onDecrementDish={(id, qty) => void handleSetDishQuantity(id, Math.max(0, qty - 1))}
            onRemoveDish={(id) => void handleRemoveDish(id)}
            onOpenCart={() => setScreen("cart")}
            onPreviewOrder={() => void handlePreviewOrder()}
            onOpenAddressSetup={() => {
              setAddressError("");
              setAddressSetupOpen(true);
            }}
            onRequireAuth={() => setAuthModalOpen(true)}
          />
        )}

        {screen === "menu" && (
          <RestaurantMenuScreen
            isAuthenticated={isAuthenticated}
            menu={menu}
            loading={loadingMenu}
            cart={cart}
            defaultAddress={defaultAddress}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            previewing={previewing}
            replaceConflict={replaceConflict}
            onAddDish={(d) => void handleAddDish(d)}
            onIncrementDish={(id) => void handleAddDishById(id)}
            onDecrementDish={(id, qty) => void handleSetDishQuantity(id, Math.max(0, qty - 1))}
            onRemoveDish={(id) => void handleRemoveDish(id)}
            onCancelReplaceConflict={() => setReplaceConflict(null)}
            onConfirmReplaceConflict={() => void handleConfirmReplaceConflict()}
            onOpenCart={() => setScreen("cart")}
            onPreviewOrder={() => void handlePreviewOrder()}
            onOpenAddressSetup={() => {
              setAddressError("");
              setAddressSetupOpen(true);
            }}
            onRequireAuth={() => setAuthModalOpen(true)}
          />
        )}

        {screen === "cart" && (
          <ActiveCartScreen
            cart={cart}
            defaultAddress={defaultAddress}
            loading={loadingCart}
            previewing={previewing}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            onIncrementDish={(id) => void handleAddDishById(id)}
            onDecrementDish={(id, qty) => void handleSetDishQuantity(id, Math.max(0, qty - 1))}
            onRemoveDish={(id) => void handleRemoveDish(id)}
            onClearCart={() => void handleClearCart()}
            onOpenAddressSetup={() => {
              setAddressError("");
              setAddressSetupOpen(true);
            }}
            onAddMoreItems={() => setScreen(menu ? "menu" : "explore")}
            onPreviewOrder={() => void handlePreviewOrder()}
          />
        )}

        {screen === "preview" && (
          <OrderPreviewScreen
            preview={preview}
            cart={cart}
            placing={placingOrder}
            onEditCart={() => setScreen("cart")}
            onPlaceStandardOrder={() => void handlePlaceStandardOrder()}
            onProceedToHighValueApproval={() => void openHighValueApproval()}
          />
        )}

        {screen === "approval" && (
          <HighValueApprovalScreen
            preview={preview}
            review={hvReview}
            loading={loadingReview}
            approving={approvingHv}
            passkeyEnrolled={passkeyEnrolled}
            onCancel={() => setScreen("preview")}
            onEnrollPasskey={() => void handleEnrollPasskey()}
            onApproveAndPlace={() => void handleApproveAndPlaceHighValue()}
          />
        )}

        {screen === "history" && (
          <OrderHistoryScreen
            history={orderHistory}
            loading={loadingOrderHistory}
            loadingMore={loadingMoreHistory}
            error={orderHistoryError}
            detail={orderDetail}
            loadingDetail={loadingOrderDetail}
            onRefresh={() => void handleLoadOrderHistory()}
            onLoadMore={() => void handleLoadMoreHistory()}
            onOpenDetails={(orderId) => void handleOpenOrderDetails(orderId)}
            onCloseDetails={() => {
              orderDetailReqRef.current += 1;
              setLoadingOrderDetail(false);
              setOrderDetail(null);
            }}
            onTrack={(orderId) => void handleTrackHistoryOrder(orderId)}
          />
        )}

        {screen === "tracking" && (
          <OrderTrackingScreen
            order={order}
            refreshing={refreshingOrder}
            cancelling={cancellingOrder}
            onRefresh={() => void handleRefreshOrder()}
            onCancelOrder={() => void handleCancelOrder()}
            onStartNewRequest={() => setScreen("welcome")}
          />
        )}
      </div>

      <ToastStack toasts={toasts} onDismiss={dismissToast} />

      {isAuthenticated &&
        screen !== "cart" &&
        screen !== "preview" &&
        screen !== "approval" && (
          <MobileFloatingCartBar cart={cart} onOpenSheet={() => setMobileCartOpen(true)} />
        )}

      {mobileCartOpen && isAuthenticated && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-inverse-surface/60 lg:hidden">
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Your cart"
            className="max-h-[85dvh] w-full overflow-y-auto rounded-t-xl border-t border-outline-variant bg-surface-container-lowest p-4"
          >
            <div className="mb-2 flex items-center justify-between">
              <span className="font-mono text-xs font-bold uppercase tracking-wider text-accent-text">
                Active basket
              </span>
              <button
                type="button"
                onClick={() => setMobileCartOpen(false)}
                className="rounded-full border border-outline-variant px-3 py-1 text-xs font-bold text-on-surface cursor-pointer"
              >
                Close
              </button>
            </div>
            <PersistentCartPanel
              isAuthenticated={isAuthenticated}
              cart={cart}
              defaultAddress={defaultAddress}
              mutatingDishId={mutatingDishId}
              clearingCart={clearingCart}
              previewing={previewing}
              onIncrementDish={(id) => void handleAddDishById(id)}
              onDecrementDish={(id, qty) => void handleSetDishQuantity(id, Math.max(0, qty - 1))}
              onRemoveDish={(id) => void handleRemoveDish(id)}
              onOpenCart={() => {
                setMobileCartOpen(false);
                setScreen("cart");
              }}
              onPreviewOrder={() => {
                setMobileCartOpen(false);
                void handlePreviewOrder();
              }}
              onOpenAddressSetup={() => {
                setMobileCartOpen(false);
                setAddressError("");
                setAddressSetupOpen(true);
              }}
              onRequireAuth={() => setAuthModalOpen(true)}
            />
          </div>
        </div>
      )}

      {mcpSetupOpen && isAuthenticated && (
        <McpSetupCard
          mcpToken={bearerToken}
          csrfToken={csrfToken}
          onRegeneratedToken={(next) => {
            setBearerToken(next);
            setBanner({ tone: "success", message: "MCP token rotated. Prior MCP tokens revoked." });
          }}
          onClose={() => setMcpSetupOpen(false)}
        />
      )}

      {prefsModalMode && profile && (
        <OnboardingPreferences
          profile={profile}
          isOnboarding={prefsModalMode === "onboarding"}
          saving={savingPrefs}
          errorMsg={prefsError}
          onSave={(next) => void handleSavePreferences(next)}
          onSkipOrClose={() => setPrefsModalMode(null)}
        />
      )}

      {addressSetupOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="address-setup-title"
            onSubmit={handleSaveAddressSetup}
            className="flex max-h-[calc(100dvh-2rem)] w-full max-w-lg flex-col overflow-hidden rounded-md border border-outline-variant bg-surface-container-lowest p-5 sm:p-6"
          >
            <div className="shrink-0 space-y-2">
              <h2 id="address-setup-title" className="font-headline text-2xl font-medium text-on-surface">
                Set delivery address
              </h2>
              <p className="text-sm text-on-surface-variant">
                Provide your street address and coordinates so ETA and delivery routing are accurate.
              </p>
              {addressError && (
                <div role="alert" className="rounded border border-error bg-error-container px-3 py-2 text-xs text-on-error-container">
                  {addressError}
                </div>
              )}
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto py-3">
              <AddressLocationPicker
                draft={addressDraft}
                onChange={setAddressDraft}
                idPrefix="modal-addr"
                disabled={savingAddress}
              />
            </div>
            <div className="flex shrink-0 justify-end gap-2 border-t border-outline-variant pt-3">
              <button
                type="button"
                onClick={() => setAddressSetupOpen(false)}
                className="rounded-full border border-outline-variant bg-surface-container-low px-4 py-2 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={savingAddress}
                className="rounded-full bg-primary px-5 py-2 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 cursor-pointer"
              >
                {savingAddress ? "Saving..." : "Save delivery address"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
