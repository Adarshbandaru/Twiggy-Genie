import { MouseEvent, useState } from "react";
import {
  CITY_COORDINATE_BOUNDS,
  getCoordinateSourceLabel,
  parseCoordinate,
  pickPointFromGridClick,
  type DeliveryAddressDraft,
} from "../addressValidation";

interface AddressLocationPickerProps {
  draft: DeliveryAddressDraft;
  onChange: (next: DeliveryAddressDraft) => void;
  idPrefix: string;
  disabled?: boolean;
}

export function AddressLocationPicker({
  draft,
  onChange,
  idPrefix,
  disabled = false,
}: AddressLocationPickerProps) {
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState("");

  const bounds = CITY_COORDINATE_BOUNDS[draft.city];
  const hasExplicitCoords =
    draft.latInput.trim() !== "" &&
    draft.lngInput.trim() !== "" &&
    draft.coordSource !== null &&
    draft.coordSource !== undefined;
  const parsedLat = parseCoordinate(draft.latInput);
  const parsedLng = parseCoordinate(draft.lngInput);

  let markerPct: { x: number; y: number } | null = null;
  if (hasExplicitCoords && bounds && parsedLat !== null && parsedLng !== null) {
    const x = ((parsedLng - bounds.minLng) / (bounds.maxLng - bounds.minLng)) * 100;
    const y = ((bounds.maxLat - parsedLat) / (bounds.maxLat - bounds.minLat)) * 100;
    if (x >= 0 && x <= 100 && y >= 0 && y <= 100) {
      markerPct = { x, y };
    }
  }

  function handleUseBrowserLocation() {
    setGeoError("");
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      setGeoError("Browser geolocation is unavailable. Click the city grid or enter coordinates manually.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        onChange({
          ...draft,
          latInput: pos.coords.latitude.toFixed(6),
          lngInput: pos.coords.longitude.toFixed(6),
          coordSource: "device_geolocation",
        });
      },
      (err) => {
        setLocating(false);
        setGeoError(
          err.message
            ? `Location access failed (${err.message}). Click the city grid or enter coordinates manually.`
            : "Could not obtain browser location. Click the city grid or enter coordinates manually.",
        );
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 },
    );
  }

  function handleGridClick(e: MouseEvent<HTMLButtonElement>) {
    if (disabled) return;
    setGeoError("");
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const normX = (e.clientX - rect.left) / rect.width;
    const normY = (e.clientY - rect.top) / rect.height;
    const picked = pickPointFromGridClick(draft.city, normX, normY);
    if (picked) {
      onChange({ ...draft, latInput: picked.lat, lngInput: picked.lng, coordSource: "city_grid" });
    }
  }

  return (
    <div className="space-y-2.5 rounded border border-outline-variant bg-surface-container-low p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase tracking-wider text-accent-text">
          Delivery address ({draft.city})
        </span>
        <button
          type="button"
          disabled={disabled || locating}
          onClick={handleUseBrowserLocation}
          className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-lowest px-3 py-1 text-xs font-bold text-on-surface hover:bg-surface-container disabled:opacity-50 cursor-pointer"
        >
          <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
            my_location
          </span>
          {locating ? "Locating..." : "Use browser location"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <label htmlFor={`${idPrefix}-label`} className="block space-y-1">
          <span className="text-xs font-bold text-on-surface">Label</span>
          <input
            id={`${idPrefix}-label`}
            name="address_label"
            type="text"
            disabled={disabled}
            value={draft.label}
            onChange={(e) => onChange({ ...draft, label: e.target.value })}
            placeholder="Home / Office"
            className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 text-sm text-on-surface focus:border-primary focus:outline-none"
          />
        </label>

        <label htmlFor={`${idPrefix}-line`} className="block space-y-1 sm:col-span-2">
          <span className="text-xs font-bold text-on-surface">Street / area address</span>
          <input
            id={`${idPrefix}-line`}
            name="address_line"
            type="text"
            disabled={disabled}
            value={draft.addressLine}
            onChange={(e) => onChange({ ...draft, addressLine: e.target.value })}
            placeholder="Flat / street / neighbourhood"
            className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 text-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none"
          />
        </label>
      </div>

      {bounds && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] text-on-surface-variant">
            <span>Click anywhere in the {draft.city} grid to pin coordinates:</span>
            <span className="font-mono">
              {parsedLat !== null && parsedLng !== null
                ? `${parsedLat.toFixed(4)}, ${parsedLng.toFixed(4)}`
                : "No pin selected"}
            </span>
          </div>
          <button
            type="button"
            disabled={disabled}
            onClick={handleGridClick}
            aria-label={`Select delivery coordinates on ${draft.city} map grid`}
            className="relative h-20 w-full overflow-hidden rounded border border-outline-variant bg-surface-container-lowest text-left cursor-crosshair focus:border-primary focus:outline-none"
          >
            <div
              className="pointer-events-none absolute inset-0 opacity-30"
              style={{
                backgroundImage:
                  "linear-gradient(to right, currentColor 1px, transparent 1px), linear-gradient(to bottom, currentColor 1px, transparent 1px)",
                backgroundSize: "24px 24px",
              }}
            />
            <span className="pointer-events-none absolute left-2 top-1 font-mono text-[10px] text-on-surface-variant">
              {draft.city} ({bounds.minLat.toFixed(2)}–{bounds.maxLat.toFixed(2)}°N)
            </span>
            {markerPct && (
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 h-3.5 w-3.5 rounded-full border-2 border-on-primary bg-primary shadow"
                style={{ left: `${markerPct.x}%`, top: `${markerPct.y}%` }}
              />
            )}
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2.5">
        <label htmlFor={`${idPrefix}-lat`} className="block space-y-1">
          <span className="text-xs font-bold text-on-surface">Latitude</span>
          <input
            id={`${idPrefix}-lat`}
            name="lat"
            type="number"
            step="0.0001"
            min={-90}
            max={90}
            disabled={disabled}
            value={draft.latInput}
            onChange={(e) => onChange({ ...draft, latInput: e.target.value, coordSource: "manual_entry" })}
            placeholder="e.g. 19.0760"
            className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-mono text-sm text-on-surface tabular-nums focus:border-primary focus:outline-none"
          />
        </label>

        <label htmlFor={`${idPrefix}-lng`} className="block space-y-1">
          <span className="text-xs font-bold text-on-surface">Longitude</span>
          <input
            id={`${idPrefix}-lng`}
            name="lng"
            type="number"
            step="0.0001"
            min={-180}
            max={180}
            disabled={disabled}
            value={draft.lngInput}
            onChange={(e) => onChange({ ...draft, lngInput: e.target.value, coordSource: "manual_entry" })}
            placeholder="e.g. 72.8777"
            className="w-full rounded border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-mono text-sm text-on-surface tabular-nums focus:border-primary focus:outline-none"
          />
        </label>
      </div>

      <p data-testid="coord-source-label" className="font-mono text-[11px] text-on-surface-variant">
        {getCoordinateSourceLabel(
          parsedLat !== null && parsedLng !== null ? (draft.coordSource ?? "manual_entry") : null,
        )}
      </p>

      {geoError && (
        <p role="alert" className="text-xs font-bold text-error">
          {geoError}
        </p>
      )}
    </div>
  );
}
