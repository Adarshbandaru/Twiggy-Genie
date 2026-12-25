import { useCallback, useEffect, useState } from "react";
import { AuthGate, type AuthSuccessPayload } from "./components/AuthGate";
import { BackHeader, ShellHeader } from "./components/ShellHeader";
import { StatusBanner } from "./components/UiPrimitives";
import { callMcpTool } from "./mcpClient";
import { ActiveCartScreen } from "./screens/ActiveCartScreen";
import { DiscoveryScreen } from "./screens/DiscoveryScreen";
import { GenieConversationScreen } from "./screens/GenieConversationScreen";
import { HighValueApprovalScreen } from "./screens/HighValueApprovalScreen";
import { OrderPreviewScreen } from "./screens/OrderPreviewScreen";
import { OrderTrackingScreen } from "./screens/OrderTrackingScreen";
import { RestaurantMenuScreen } from "./screens/RestaurantMenuScreen";
import { WelcomeScreen } from "./screens/WelcomeScreen";
import {
  formatInr,
  type AppScreen,
  type CartView,
  type ChatBubble,
  type HighValueReview,
  type MenuDish,
  type MenuResponse,
  type OrderPreview,
  type OrderView,
  type RestaurantSummary,
  type ToolEvent,
  type UserProfile,
} from "./types";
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
  // Authentication state (strictly in-memory; never persisted to localStorage/sessionStorage/URLs)
  const [userId, setUserId] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState("");
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [bearerToken, setBearerToken] = useState<string | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [passkeyEnrolled, setPasskeyEnrolled] = useState(false);

  // Navigation & feedback state
  const [screen, setScreen] = useState<AppScreen>("welcome");
  const [banner, setBanner] = useState<{ tone: "error" | "warning" | "success" | "info"; message: string } | null>(null);

  // Domain state backed by real MCP + REST APIs
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [loadingRestaurants, setLoadingRestaurants] = useState(false);
  const [menu, setMenu] = useState<MenuResponse | null>(null);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [cart, setCart] = useState<CartView | null>(null);
  const [loadingCart, setLoadingCart] = useState(false);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);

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

  const showError = useCallback((err: unknown, fallback: string) => {
    setBanner({ tone: "error", message: err instanceof Error ? err.message : fallback });
  }, []);

  const loadRestaurants = useCallback(
    async (token: string, city: string, filters?: { cuisine?: string; maxPriceBand?: number }) => {
      setLoadingRestaurants(true);
      try {
        const res = await callMcpTool<{ restaurants: RestaurantSummary[] }>(token, "search_restaurants", {
          city,
          open_only: true,
          limit: 30,
          ...(filters?.cuisine ? { cuisine: filters.cuisine } : {}),
          ...(filters?.maxPriceBand ? { max_price_band: filters.maxPriceBand } : {}),
        });
        setRestaurants(res.restaurants || []);
      } catch (err) {
        showError(err, "Failed to load restaurants");
      } finally {
        setLoadingRestaurants(false);
      }
    },
    [showError],
  );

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

  useEffect(() => {
    if (bearerToken && profile) {
      void loadRestaurants(bearerToken, profile.city);
      void refreshCart(bearerToken);
    }
  }, [bearerToken, profile, loadRestaurants, refreshCart]);

  function handleAuthenticated(payload: AuthSuccessPayload) {
    setUserId(payload.userId);
    setUserEmail(payload.email);
    setProfile(payload.profile);
    setBearerToken(payload.mcpToken);
    setCsrfToken(payload.csrfToken);
    setScreen("welcome");
    setBanner({ tone: "success", message: "Interactive browser session active (HttpOnly cookie + CSRF)." });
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
    setRestaurants([]);
    setMenu(null);
    setCart(null);
    setMessages([]);
    setPreview(null);
    setHvReview(null);
    setOrder(null);
    setBanner(null);
    setScreen("welcome");
  }

  async function openRestaurantMenu(restaurant: RestaurantSummary) {
    if (!bearerToken) return;
    setScreen("menu");
    setLoadingMenu(true);
    setBanner(null);
    try {
      const res = await callMcpTool<MenuResponse>(bearerToken, "get_menu", {
        restaurant_id: restaurant.id,
      });
      setMenu(res);
    } catch (err) {
      showError(err, "Failed to load restaurant menu");
    } finally {
      setLoadingMenu(false);
    }
  }

  async function handleAddDishById(dishId: string) {
    if (!bearerToken) return;
    setAddingDishId(dishId);
    setBanner(null);
    try {
      const updated = await callMcpTool<CartView>(bearerToken, "add_to_cart", {
        dish_id: dishId,
        quantity: 1,
      });
      setCart(updated);
      setBanner({ tone: "success", message: "Added to cart." });
    } catch (err) {
      showError(err, "Could not add dish to cart");
    } finally {
      setAddingDishId(null);
    }
  }

  async function handleAddDish(dish: MenuDish) {
    await handleAddDishById(dish.id);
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
          } else if (eventType === "preview" || eventType === "order_preview") {
            setPreview(payload as unknown as OrderPreview);
            setScreen("preview");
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

  async function handlePreviewOrder() {
    if (!bearerToken) return;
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
      setBanner({ tone: "success", message: "Order placed and confirmed by server." });
    } catch (err) {
      showError(err, "Order placement failed");
    } finally {
      setPlacingOrder(false);
    }
  }

  async function openHighValueApproval() {
    if (!preview) return;
    setScreen("approval");
    setLoadingReview(true);
    setBanner(null);
    try {
      const res = await fetch(`/api/orders/confirmations/${preview.confirmation_id}/review`, {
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
      setBanner({ tone: "success", message: "High-value order approved via WebAuthn and placed." });
    } catch (err) {
      showError(err, "High-value approval cancelled or failed");
    } finally {
      setApprovingHv(false);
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
      setBanner({ tone: "info", message: "Order cancelled." });
    } catch (err) {
      showError(err, "Order could not be cancelled");
    } finally {
      setCancellingOrder(false);
    }
  }

  if (!bearerToken || !profile) {
    return <AuthGate onAuthenticated={handleAuthenticated} />;
  }

  const cartCount = (cart?.items ?? []).reduce((acc, item) => acc + item.quantity, 0);
  const useMinimalHeader =
    screen === "menu" || screen === "cart" || screen === "preview" || screen === "approval";

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col">
      {useMinimalHeader ? (
        <BackHeader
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
          activeScreen={screen}
          city={profile.city}
          userEmail={userEmail}
          cartCount={cartCount}
          passkeyEnrolled={passkeyEnrolled}
          onNavigate={(next) => {
            setBanner(null);
            setScreen(next);
          }}
          onEnrollPasskey={() => void handleEnrollPasskey()}
          onRotateSession={() => void handleRotateSession()}
          onLogout={() => void handleLogout()}
        />
      )}

      {banner && (
        <div className="editorial-container pt-4">
          <StatusBanner tone={banner.tone} message={banner.message} onDismiss={() => setBanner(null)} />
        </div>
      )}

      <div className="flex-1">
        {screen === "welcome" && (
          <WelcomeScreen
            userEmail={userEmail}
            profile={profile}
            restaurants={restaurants}
            loadingRestaurants={loadingRestaurants}
            hasConversation={messages.length > 0}
            onAskGenie={(p) => void handleSendChat(p)}
            onOpenExplore={() => setScreen("explore")}
            onSelectRestaurant={(r) => void openRestaurantMenu(r)}
            onResumeGenie={() => setScreen("genie")}
          />
        )}

        {screen === "genie" && (
          <GenieConversationScreen
            profile={profile}
            messages={messages}
            streaming={streaming}
            cart={cart}
            onSendMessage={(t) => void handleSendChat(t)}
            onNewConversation={() => setMessages([])}
            onOpenExplore={() => setScreen("explore")}
            onOpenCart={() => setScreen("cart")}
            onPreviewOrder={() => void handlePreviewOrder()}
          />
        )}

        {screen === "explore" && (
          <DiscoveryScreen
            profile={profile}
            restaurants={restaurants}
            loading={loadingRestaurants}
            onRefresh={(filters) => void loadRestaurants(bearerToken, profile.city, filters)}
            onSelectRestaurant={(r) => void openRestaurantMenu(r)}
            onAskGenieCompare={(p) => void handleSendChat(p)}
          />
        )}

        {screen === "menu" && (
          <RestaurantMenuScreen
            menu={menu}
            loading={loadingMenu}
            cart={cart}
            addingDishId={addingDishId}
            onAddDish={(d) => void handleAddDish(d)}
            onOpenCart={() => setScreen("cart")}
          />
        )}

        {screen === "cart" && (
          <ActiveCartScreen
            cart={cart}
            loading={loadingCart}
            previewing={previewing}
            addingDishId={addingDishId}
            onIncrementDish={(id) => void handleAddDishById(id)}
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
    </div>
  );
}
