import { FormEvent, useState } from "react";
import { CollapsibleSection } from "../components/UiPrimitives";
import { formatInr, type CartView, type ChatBubble, type UserProfile } from "../types";

interface GenieConversationScreenProps {
  profile: UserProfile;
  messages: ChatBubble[];
  streaming: boolean;
  cart: CartView | null;
  onSendMessage: (text: string) => void;
  onNewConversation: () => void;
  onOpenExplore: () => void;
  onOpenCart: () => void;
  onPreviewOrder: () => void;
}

export function GenieConversationScreen({
  profile,
  messages,
  streaming,
  cart,
  onSendMessage,
  onNewConversation,
  onOpenExplore,
  onOpenCart,
  onPreviewOrder,
}: GenieConversationScreenProps) {
  const [input, setInput] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    onSendMessage(text);
  }

  return (
    <main className="editorial-container py-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Main conversation column */}
        <section className="tg-card flex min-h-[70vh] flex-col rounded-md border border-outline-variant bg-surface-container-lowest lg:col-span-8">
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-outline-variant px-5 py-3.5">
            <div>
              <h1 className="font-headline text-2xl font-medium text-on-surface">
                Genie conversation
              </h1>
              <p className="text-xs text-on-surface-variant">
                {profile.city} · Diet: <span className="font-bold">{profile.diet}</span>
                {profile.allergens.length > 0 ? ` · Excluding: ${profile.allergens.join(", ")}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onOpenExplore}
                className="rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Explore kitchens
              </button>
              <button
                type="button"
                onClick={onNewConversation}
                className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                  edit_square
                </span>
                New
              </button>
            </div>
          </header>

          <div className="flex-1 space-y-5 overflow-y-auto p-5">
            {messages.length === 0 ? (
              <div className="rounded border border-outline-variant bg-surface-container-low p-6 text-center space-y-2">
                <p className="font-headline text-xl text-on-surface">Start a dining request</p>
                <p className="text-sm text-on-surface-variant">
                  Ask Genie to search open kitchens, inspect a menu (e.g. "menu R001"), add dishes (e.g.
                  "add D0001 qty 2"), or say "preview order".
                </p>
              </div>
            ) : (
              messages.map((m) => (
                <article
                  key={m.id}
                  className={
                    m.role === "user"
                      ? "ml-auto max-w-[85%] rounded border border-primary bg-surface-container-low px-4 py-3 text-sm text-on-surface"
                      : "space-y-3 border-l-2 border-primary pl-4"
                  }
                >
                  <p className="font-mono text-[11px] uppercase tracking-wider text-on-surface-variant">
                    {m.role === "user" ? "You" : "Genie concierge"}
                  </p>

                  {m.tools && m.tools.length > 0 && (
                    <CollapsibleSection title={`MCP tool activity (${m.tools.length})`}>
                      <div className="flex flex-wrap gap-1.5">
                        {m.tools.map((t, idx) => (
                          <span
                            key={`${t.tool}-${idx}`}
                            className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[11px] ${
                              t.isError
                                ? "border-error bg-error-container text-on-error-container"
                                : t.phase === "result"
                                  ? "border-success bg-success-container text-on-success-container"
                                  : "border-outline-variant bg-surface-container text-on-surface-variant"
                            }`}
                          >
                            {t.tool}: {t.phase}
                          </span>
                        ))}
                      </div>
                    </CollapsibleSection>
                  )}

                  <div className="whitespace-pre-wrap text-sm leading-relaxed text-on-surface">
                    {m.text ||
                      (streaming ? (
                        <span className="inline-flex items-center gap-2 text-on-surface-variant">
                          <span className="inline-block h-2 w-2 rounded-full bg-accent-border tg-pulse-dot" aria-hidden="true" />
                          Consulting kitchen catalog...
                        </span>
                      ) : (
                        ""
                      ))}
                  </div>
                </article>
              ))
            )}
          </div>

          <footer className="border-t border-outline-variant bg-surface-container-low p-4">
            <form onSubmit={handleSubmit} className="flex items-center gap-2">
              <input
                id="genie-message"
                name="message"
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={streaming}
                placeholder="Ask Genie to find dishes, modify your cart, or preview your order..."
                className="flex-1 rounded-full border border-outline-variant bg-surface-container-lowest px-4 py-2.5 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-60"
              />
              <button
                type="submit"
                disabled={streaming || !input.trim()}
                className="rounded-full bg-primary px-5 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 transition-colors cursor-pointer"
              >
                {streaming ? "Sending..." : "Send"}
              </button>
            </form>
          </footer>
        </section>

        {/* Right sticky Current Cart aside */}
        <aside className="lg:col-span-4">
          <div className="sticky top-24 rounded border border-outline-variant bg-surface-container-low p-5 space-y-4">
            <div className="flex items-baseline justify-between border-b border-outline-variant pb-3">
              <h2 className="font-headline text-2xl font-medium text-on-surface">Current cart</h2>
              {cart && cart.items.length > 0 && (
                <span className="rounded-full bg-success-container px-2.5 py-0.5 text-[11px] font-bold text-on-success-container">
                  In your cart
                </span>
              )}
            </div>

            {!cart || cart.items.length === 0 ? (
              <p className="text-sm text-on-surface-variant">
                Your cart is empty. Ask Genie to add a dish or browse a restaurant menu.
              </p>
            ) : (
              <>
                <p className="text-sm font-bold text-on-surface">{cart.restaurant_name}</p>
                <ul className="divide-y divide-outline-variant text-sm">
                  {cart.items.map((item) => (
                    <li key={item.dish_id} className="flex items-start justify-between gap-3 py-2.5">
                      <div>
                        <p className="font-bold text-on-surface">
                          {item.quantity}x {item.dish_name}
                        </p>
                        <p className="font-mono text-[11px] text-on-surface-variant">{item.dish_id}</p>
                      </div>
                      <span className="font-mono text-sm text-on-surface tabular-nums">
                        {formatInr(item.line_total)}
                      </span>
                    </li>
                  ))}
                </ul>

                <div className="space-y-1.5 border-t border-outline-variant pt-3 text-sm">
                  <div className="flex justify-between text-on-surface-variant">
                    <span>Subtotal</span>
                    <span className="font-mono tabular-nums">{formatInr(cart.subtotal)}</span>
                  </div>
                  <div className="flex justify-between font-bold text-on-surface">
                    <span>Estimated total</span>
                    <span className="font-mono tabular-nums">{formatInr(cart.total_amount)}</span>
                  </div>
                </div>

                {cart.requires_high_value_approval && (
                  <p className="rounded border border-warning bg-warning-container px-3 py-2 text-xs text-on-warning-container">
                    Total exceeds ₹2,000. Explicit WebAuthn human approval will be required before placing.
                  </p>
                )}

                <div className="flex flex-col gap-2 pt-1">
                  <button
                    type="button"
                    onClick={onOpenCart}
                    className="w-full rounded-full border border-outline-variant bg-surface-container-lowest py-2 text-sm font-bold text-on-surface hover:bg-surface-container transition-colors cursor-pointer"
                  >
                    Review cart
                  </button>
                  <button
                    type="button"
                    onClick={onPreviewOrder}
                    className="w-full rounded-full bg-primary py-2 text-sm font-bold text-on-primary hover:bg-primary-container transition-colors cursor-pointer"
                  >
                    Preview order
                  </button>
                </div>
              </>
            )}
          </div>
        </aside>
      </div>
    </main>
  );
}
