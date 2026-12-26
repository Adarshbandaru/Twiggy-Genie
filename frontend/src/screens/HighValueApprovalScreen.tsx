import { formatInr, type HighValueReview, type OrderPreview } from "../types";

interface HighValueApprovalScreenProps {
  preview: OrderPreview | null;
  review: HighValueReview | null;
  loading: boolean;
  approving: boolean;
  passkeyEnrolled: boolean;
  onCancel: () => void;
  onEnrollPasskey: () => void;
  onApproveAndPlace: () => void;
}

export function HighValueApprovalScreen({
  preview,
  review,
  loading,
  approving,
  passkeyEnrolled,
  onCancel,
  onEnrollPasskey,
  onApproveAndPlace,
}: HighValueApprovalScreenProps) {
  if (!preview) {
    return (
      <main className="editorial-container py-14">
        <div className="mx-auto max-w-md rounded border border-outline-variant bg-surface-container-low p-8 text-center space-y-4">
          <h1 className="font-headline text-3xl font-medium text-on-surface">No approval pending</h1>
          <button
            type="button"
            onClick={onCancel}
            className="rounded-full bg-primary px-6 py-2.5 text-sm font-bold text-on-primary cursor-pointer"
          >
            Back to preview
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="editorial-container py-10">
      <section className="tg-card mx-auto max-w-xl rounded-md border border-accent-border bg-surface-container-lowest p-6 sm:p-8 space-y-6">
        <header className="space-y-2 border-b border-outline-variant pb-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-warning-container px-3 py-1 text-xs font-bold text-on-warning-container">
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              verified_user
            </span>
            Human approval required (&gt; ₹2,000)
          </div>
          <h1 className="font-display text-4xl font-medium text-on-surface">
            Confirm {formatInr(review?.total_amount ?? preview.total_amount)} order
          </h1>
          <p className="text-sm text-on-surface-variant">
            This step requires a real browser WebAuthn passkey assertion bound to your user ID, confirmation
            snapshot, cart hash, and exact total. AI agents and MCP tokens cannot perform this action.
          </p>
        </header>

        {loading ? (
          <div className="h-40 rounded border border-outline-variant bg-surface-container-low animate-pulse" />
        ) : review ? (
          <div className="space-y-4">
            <div className="rounded border border-outline-variant bg-surface-container-low p-4 space-y-1 text-sm">
              <p className="font-bold text-on-surface">{review.restaurant_name}</p>
              <p className="text-on-surface-variant">
                {review.delivery_address.label}: {review.delivery_address.address_line},{" "}
                {review.delivery_address.city}
              </p>
              <p className="font-mono text-xs text-on-surface-variant">
                Cart hash: {review.cart_hash.slice(0, 20)}… · Expires:{" "}
                {new Date(review.expires_at).toLocaleTimeString()}
              </p>
            </div>

            <ul className="divide-y divide-outline-variant rounded border border-outline-variant px-4 text-sm">
              {review.items.map((item) => (
                <li key={item.dish_id} className="flex justify-between gap-4 py-2.5">
                  <span className="text-on-surface">
                    {item.quantity}x {item.dish_name}
                  </span>
                  <span className="font-mono tabular-nums">{formatInr(item.line_total)}</span>
                </li>
              ))}
            </ul>

            <p className="text-xs text-on-surface-variant leading-relaxed">{review.allergens_notice}</p>
          </div>
        ) : null}

        {!passkeyEnrolled && (
          <div className="rounded border border-outline-variant bg-surface-container-low p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-on-surface-variant">
              No passkey enrolled in this session yet. Enroll an ES256 passkey before approving.
            </p>
            <button
              type="button"
              onClick={onEnrollPasskey}
              className="shrink-0 rounded-full border border-outline-variant bg-surface-container-lowest px-4 py-1.5 text-xs font-bold text-on-surface hover:bg-surface-container cursor-pointer"
            >
              Enroll passkey
            </button>
          </div>
        )}

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-full border border-outline-variant bg-surface-container-low px-6 py-2.5 text-sm font-bold text-on-surface hover:bg-surface-container cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={loading || approving || !review}
            onClick={onApproveAndPlace}
            className="rounded-full bg-secondary px-6 py-2.5 text-sm font-bold text-on-secondary hover:opacity-90 disabled:opacity-50 transition-opacity cursor-pointer"
          >
            {approving
              ? "Verifying passkey..."
              : `Approve and place order (${formatInr(review?.total_amount ?? preview.total_amount)})`}
          </button>
        </div>
      </section>
    </main>
  );
}
