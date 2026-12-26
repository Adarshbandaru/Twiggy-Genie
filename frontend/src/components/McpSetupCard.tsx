import { useState } from "react";

interface McpSetupCardProps {
  mcpToken: string | null;
  csrfToken: string | null;
  onRegeneratedToken: (nextToken: string) => void;
  onClose: () => void;
}

export function McpSetupCard({
  mcpToken,
  csrfToken,
  onRegeneratedToken,
  onClose,
}: McpSetupCardProps) {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [showToken, setShowToken] = useState(false);

  const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:8010";
  const mcpUrl = `${origin}/mcp`;

  const clientConfigSnippet = JSON.stringify(
    {
      mcpServers: {
        "twiggy-genie": {
          url: mcpUrl,
          headers: {
            Authorization: `Bearer ${mcpToken ?? "<YOUR_MCP_BEARER_TOKEN>"}`,
          },
        },
      },
    },
    null,
    2,
  );

  async function copyValue(key: string, value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      setErrorMsg("Clipboard access denied by browser. Copy the text manually.");
    }
  }

  async function handleRegenerate() {
    if (!csrfToken) return;
    setErrorMsg("");
    setRegenerating(true);
    try {
      const res = await fetch("/api/session/mcp-token", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data?.mcp_token) {
        setErrorMsg("Could not regenerate MCP token. Ensure your browser session is active.");
        return;
      }
      onRegeneratedToken(data.mcp_token as string);
      setShowToken(true);
    } catch {
      setErrorMsg("Unable to reach /api/session/mcp-token.");
    } finally {
      setRegenerating(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-inverse-surface/60 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="mcp-setup-title"
        className="flex max-h-[calc(100dvh-2rem)] w-full max-w-xl flex-col overflow-hidden rounded-md border border-outline-variant bg-surface-container-lowest p-5 sm:p-6"
      >
        <header className="flex items-start justify-between gap-3 border-b border-outline-variant pb-3">
          <div>
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent-text">
              External AI assistant integration
            </p>
            <h2 id="mcp-setup-title" className="font-headline text-2xl font-medium text-on-surface">
              Connect via Remote MCP
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close MCP setup"
            className="material-symbols-outlined h-9 w-9 rounded-full text-on-surface hover:bg-surface-container cursor-pointer"
          >
            close
          </button>
        </header>

        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto py-4 text-sm">
          <p className="text-on-surface-variant">
            Connect Claude Desktop, Cursor, or MCP Inspector to Twiggy Genie&apos;s remote Streamable
            HTTP server exposing the 8 commerce tools (`search_restaurants`, `get_menu`,
            `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`,
            `cancel_order`).
          </p>

          {errorMsg && (
            <div role="alert" className="rounded border border-error bg-error-container px-3 py-2 text-xs text-on-error-container">
              {errorMsg}
            </div>
          )}

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-on-surface">Remote MCP Endpoint</span>
              <button
                type="button"
                onClick={() => void copyValue("url", mcpUrl)}
                className="text-xs font-bold text-primary hover:underline cursor-pointer"
              >
                {copiedKey === "url" ? "Copied!" : "Copy URL"}
              </button>
            </div>
            <pre className="overflow-x-auto rounded border border-outline-variant bg-surface-container-low px-3 py-2 font-mono text-xs text-on-surface">
              {mcpUrl}
            </pre>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-bold text-on-surface">Your Scoped MCP Bearer Token</span>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setShowToken((v) => !v)}
                  className="text-xs font-bold text-on-surface-variant hover:underline cursor-pointer"
                >
                  {showToken ? "Hide" : "Reveal"}
                </button>
                {mcpToken && (
                  <button
                    type="button"
                    onClick={() => void copyValue("token", mcpToken)}
                    className="text-xs font-bold text-primary hover:underline cursor-pointer"
                  >
                    {copiedKey === "token" ? "Copied!" : "Copy token"}
                  </button>
                )}
              </div>
            </div>
            <div className="rounded border border-outline-variant bg-surface-container-low px-3 py-2 font-mono text-xs text-on-surface break-all">
              {mcpToken
                ? showToken
                  ? mcpToken
                  : `${mcpToken.slice(0, 8)}••••••••••••••••••••••••`
                : "Sign in again to mint an in-memory MCP token."}
            </div>
            {csrfToken && (
              <button
                type="button"
                disabled={regenerating}
                onClick={() => void handleRegenerate()}
                className="rounded-full border border-outline-variant bg-surface-container-low px-3.5 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container disabled:opacity-50 cursor-pointer"
              >
                {regenerating ? "Regenerating..." : "Revoke old & regenerate token"}
              </button>
            )}
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-on-surface">Client Configuration JSON</span>
              <button
                type="button"
                onClick={() => void copyValue("cfg", clientConfigSnippet)}
                className="text-xs font-bold text-primary hover:underline cursor-pointer"
              >
                {copiedKey === "cfg" ? "Copied!" : "Copy JSON"}
              </button>
            </div>
            <pre className="overflow-x-auto rounded border border-outline-variant bg-surface-container-low p-3 font-mono text-[11px] text-on-surface">
              {showToken
                ? clientConfigSnippet
                : clientConfigSnippet.replace(mcpToken ?? "", "<YOUR_MCP_BEARER_TOKEN>")}
            </pre>
          </div>
        </div>

        <footer className="flex justify-end border-t border-outline-variant pt-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-full bg-primary px-5 py-2 text-sm font-bold text-on-primary hover:bg-primary-container cursor-pointer"
          >
            Done
          </button>
        </footer>
      </div>
    </div>
  );
}
