import { FormEvent, useEffect, useRef, useState } from "react";
import { PersistentCartPanel } from "../components/PersistentCartSidebar";
import { CollapsibleSection } from "../components/UiPrimitives";
import {
  formatInr,
  type CartView,
  type ChatBubble,
  type DeliveryAddress,
  type OrderPreview,
  type UserProfile,
} from "../types";

interface GenieConversationScreenProps {
  isAuthenticated: boolean;
  profile: UserProfile;
  messages: ChatBubble[];
  streaming: boolean;
  cart: CartView | null;
  defaultAddress: DeliveryAddress | null;
  mutatingDishId: string | null;
  clearingCart: boolean;
  previewing: boolean;
  placingOrder: boolean;
  onSendMessage: (text: string) => void;
  onNewConversation: () => void;
  onOpenExplore: () => void;
  onOpenCart: () => void;
  onPreviewOrder: () => void;
  onConfirmInlinePreview: (preview: OrderPreview) => void;
  onDismissInlinePreview: (bubbleId: string) => void;
  onIncrementDish: (dishId: string) => void;
  onDecrementDish: (dishId: string, qty: number) => void;
  onRemoveDish: (dishId: string) => void;
  onOpenAddressSetup: () => void;
  onRequireAuth: () => void;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function GenieConversationScreen({
  isAuthenticated,
  profile,
  messages,
  streaming,
  cart,
  defaultAddress,
  mutatingDishId,
  clearingCart,
  previewing,
  placingOrder,
  onSendMessage,
  onNewConversation,
  onOpenExplore,
  onOpenCart,
  onPreviewOrder,
  onConfirmInlinePreview,
  onDismissInlinePreview,
  onIncrementDish,
  onDecrementDish,
  onRemoveDish,
  onOpenAddressSetup,
  onRequireAuth,
}: GenieConversationScreenProps) {
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const [readAloud, setReadAloud] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState("");
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const lastSpokenIdRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  useEffect(() => {
    if (!readAloud || streaming || messages.length === 0) return;
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const latest = messages[messages.length - 1];
    if (latest.role !== "assistant" || !latest.text || latest.id === lastSpokenIdRef.current) return;
    lastSpokenIdRef.current = latest.id;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(latest.text);
    utterance.onerror = () => setVoiceNotice("Text-to-speech playback failed.");
    window.speechSynthesis.speak(utterance);
  }, [messages, streaming, readAloud]);

  function handleToggleVoiceInput() {
    setVoiceNotice("");
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const w = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
    if (!Ctor) {
      setVoiceNotice("Speech recognition is not supported in this browser. Use text input instead.");
      return;
    }
    try {
      const rec = new Ctor();
      rec.lang = "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript?.trim() ?? "";
        if (transcript) {
          setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
        }
      };
      rec.onerror = (ev) => {
        setListening(false);
        setVoiceNotice(
          ev.error === "not-allowed"
            ? "Microphone permission was denied. Allow microphone access or type your request."
            : `Voice recognition error (${ev.error ?? "unknown"}). Please type your request.`,
        );
      };
      rec.onend = () => setListening(false);
      recognitionRef.current = rec;
      setListening(true);
      rec.start();
    } catch {
      setListening(false);
      setVoiceNotice("Could not start microphone recognition.");
    }
  }

  function handleToggleReadAloud() {
    setVoiceNotice("");
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setVoiceNotice("Text-to-speech is unavailable in this browser.");
      return;
    }
    const next = !readAloud;
    if (!next) {
      window.speechSynthesis.cancel();
    }
    setReadAloud(next);
  }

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
        <section className="tg-card flex min-h-[70vh] flex-col rounded-md border border-outline-variant bg-surface-container-lowest lg:col-span-8">
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-outline-variant px-5 py-3.5">
            <div>
              <h1 className="font-headline text-2xl font-medium text-on-surface">
                Genie concierge
              </h1>
              <p className="text-xs text-on-surface-variant">
                {profile.city} ·{" "}
                {isAuthenticated ? (
                  <>
                    Diet: <span className="font-bold">{profile.diet}</span>
                    {profile.allergens.length > 0 ? ` · Excluding: ${profile.allergens.join(", ")}` : ""}
                  </>
                ) : (
                  "Guest discovery mode · Sign in to chat & order"
                )}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {isAuthenticated && (
                <>
                  <button
                    type="button"
                    aria-pressed={readAloud}
                    onClick={handleToggleReadAloud}
                    className={`inline-flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs font-bold cursor-pointer ${
                      readAloud
                        ? "border-primary bg-primary-container text-on-primary-container"
                        : "border-outline-variant bg-surface-container-low text-on-surface hover:bg-surface-container"
                    }`}
                  >
                    <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                      volume_up
                    </span>
                    Read answers aloud
                  </button>
                  <button
                    type="button"
                    onClick={onNewConversation}
                    className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                  >
                    <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                      edit_square
                    </span>
                    New chat
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={onOpenExplore}
                className="rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
              >
                Explore kitchens
              </button>
            </div>
          </header>

          {voiceNotice && (
            <div role="status" className="mx-5 mt-3 rounded border border-warning bg-warning-container px-3 py-2 text-xs text-on-warning-container">
              {voiceNotice}
            </div>
          )}

          <div className="flex-1 space-y-5 overflow-y-auto p-5">
            {!isAuthenticated ? (
              <div className="mx-auto max-w-md rounded border border-outline-variant bg-surface-container-low p-6 text-center space-y-3">
                <h2 className="font-headline text-2xl text-on-surface">Sign in to order with Genie</h2>
                <p className="text-sm text-on-surface-variant">
                  Browse open kitchens and menus freely as a guest, or sign in to use Genie AI chat,
                  personalized diet guardrails, and live cart checkout.
                </p>
                <button
                  type="button"
                  onClick={onRequireAuth}
                  className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
                >
                  Sign in / Create account
                </button>
              </div>
            ) : messages.length === 0 ? (
              <div className="rounded border border-outline-variant bg-surface-container-low p-6 text-center space-y-2">
                <p className="font-headline text-xl text-on-surface">Start a dining request</p>
                <p className="text-sm text-on-surface-variant">
                  Ask Genie to search open kitchens, inspect a menu (e.g. &ldquo;menu R001&rdquo;), add
                  dishes (e.g. &ldquo;add D0001 qty 2&rdquo;), or say &ldquo;preview order&rdquo;.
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

                  {/* Inline Genie Order Confirmation Card */}
                  {m.preview && (
                    <div className="rounded-md border border-accent-border border-t-2 border-t-accent-border bg-surface-container-low p-4 space-y-3 shadow-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="inline-flex items-center gap-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-accent-text">
                          <span className="h-2 w-2 rounded-full bg-warning" aria-hidden="true" />
                          Awaiting your confirmation — nothing ordered yet
                        </p>
                        <span className="font-mono text-xs text-on-surface-variant">
                          ETA {m.preview.eta_minutes} min
                        </span>
                      </div>

                      <div className="text-sm space-y-1">
                        <p className="font-headline text-xl font-medium text-on-surface">
                          {m.preview.restaurant_name}
                        </p>
                        <p className="text-xs text-on-surface-variant">
                          Deliver to {m.preview.address.label}: {m.preview.address.address_line},{" "}
                          {m.preview.address.city}
                        </p>
                      </div>

                      <dl className="space-y-1 border-t border-outline-variant pt-2 text-xs">
                        <div className="flex justify-between text-on-surface-variant">
                          <dt>Subtotal</dt>
                          <dd className="font-mono tabular-nums">{formatInr(m.preview.subtotal)}</dd>
                        </div>
                        <div className="flex justify-between text-on-surface-variant">
                          <dt>Delivery + Platform</dt>
                          <dd className="font-mono tabular-nums">
                            {formatInr(Number(m.preview.delivery_fee) + Number(m.preview.platform_fee))}
                          </dd>
                        </div>
                        <div className="flex justify-between text-on-surface-variant">
                          <dt>GST &amp; taxes</dt>
                          <dd className="font-mono tabular-nums">{formatInr(m.preview.tax_amount)}</dd>
                        </div>
                        <div className="flex justify-between border-t border-outline-variant pt-1.5 text-sm font-bold text-on-surface">
                          <dt>Total to pay</dt>
                          <dd className="font-mono tabular-nums">{formatInr(m.preview.total_amount)}</dd>
                        </div>
                      </dl>

                      {m.preview.requires_high_value_approval && (
                        <p className="text-xs font-bold text-on-warning-container">
                          Total exceeds ₹2,000 — continuing opens WebAuthn passkey approval.
                        </p>
                      )}

                      <div className="flex flex-wrap gap-2 pt-1">
                        <button
                          type="button"
                          disabled={placingOrder}
                          onClick={() => onConfirmInlinePreview(m.preview!)}
                          className="rounded-full bg-primary px-4 py-2 text-xs font-bold text-on-primary hover:bg-primary-container disabled:opacity-50 cursor-pointer"
                        >
                          {m.preview.requires_high_value_approval
                            ? "Continue to WebAuthn approval"
                            : placingOrder
                              ? "Placing order..."
                              : "Yes, place the order"}
                        </button>
                        <button
                          type="button"
                          disabled={placingOrder}
                          onClick={() => onDismissInlinePreview(m.id)}
                          className="rounded-full border border-outline-variant bg-surface-container-lowest px-4 py-2 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
                        >
                          Not yet
                        </button>
                      </div>
                    </div>
                  )}
                </article>
              ))
            )}
          </div>

          {isAuthenticated && (
            <footer className="border-t border-outline-variant bg-surface-container-low p-4">
              <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={streaming}
                  onClick={handleToggleVoiceInput}
                  aria-pressed={listening}
                  className={`inline-flex items-center gap-1 rounded-full border px-3.5 py-2.5 text-xs font-bold cursor-pointer ${
                    listening
                      ? "border-error bg-error-container text-on-error-container"
                      : "border-outline-variant bg-surface-container-lowest text-on-surface hover:bg-surface-container"
                  }`}
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    {listening ? "mic_off" : "mic"}
                  </span>
                  {listening ? "Stop" : "Talk to Genie"}
                </button>
                <input
                  id="genie-message"
                  name="message"
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={streaming}
                  placeholder="Ask Genie to find dishes, modify your cart, or preview your order..."
                  className="min-w-[200px] flex-1 rounded-full border border-outline-variant bg-surface-container-lowest px-4 py-2.5 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-60"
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
          )}
        </section>

        <aside className="hidden lg:block lg:col-span-4">
          <PersistentCartPanel
            isAuthenticated={isAuthenticated}
            cart={cart}
            defaultAddress={defaultAddress}
            mutatingDishId={mutatingDishId}
            clearingCart={clearingCart}
            previewing={previewing}
            onIncrementDish={onIncrementDish}
            onDecrementDish={onDecrementDish}
            onRemoveDish={onRemoveDish}
            onOpenCart={onOpenCart}
            onPreviewOrder={onPreviewOrder}
            onOpenAddressSetup={onOpenAddressSetup}
            onRequireAuth={onRequireAuth}
          />
        </aside>
      </div>
    </main>
  );
}
