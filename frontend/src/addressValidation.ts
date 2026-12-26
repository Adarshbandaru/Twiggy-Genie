export interface CityBounds {
  minLat: number;
  maxLat: number;
  minLng: number;
  maxLng: number;
}

/**
 * Geographic bounding boxes used solely to render the explicit click-to-pin
 * coordinate grid for each supported city. Never used as a silent fallback.
 */
export const CITY_COORDINATE_BOUNDS: Record<string, CityBounds> = {
  Bengaluru: { minLat: 12.83, maxLat: 13.10, minLng: 77.48, maxLng: 77.75 },
  Mumbai: { minLat: 18.89, maxLat: 19.27, minLng: 72.77, maxLng: 72.99 },
  Delhi: { minLat: 28.45, maxLat: 28.85, minLng: 76.95, maxLng: 77.35 },
  Hyderabad: { minLat: 17.28, maxLat: 17.56, minLng: 78.32, maxLng: 78.60 },
  Pune: { minLat: 18.42, maxLat: 18.64, minLng: 73.74, maxLng: 73.98 },
  Chennai: { minLat: 12.90, maxLat: 13.20, minLng: 80.14, maxLng: 80.32 },
};

export type CoordinateSource = "device_geolocation" | "city_grid" | "manual_entry";

export interface DeliveryAddressDraft {
  label: string;
  addressLine: string;
  city: string;
  latInput: string;
  lngInput: string;
  coordSource?: CoordinateSource | null;
}

export function getCoordinateSourceLabel(source?: CoordinateSource | null): string {
  if (source === "device_geolocation") return "Source: Browser geolocation (device position)";
  if (source === "city_grid") return "Source: Approximate city grid pin (not street-verified)";
  if (source === "manual_entry") return "Source: Manual coordinates (unverified)";
  return "No coordinates selected";
}

export interface ValidatedDeliveryAddressInput {
  label: string;
  address_line: string;
  city: string;
  lat: number;
  lng: number;
}

export type DraftValidationResult =
  | { valid: true; value: ValidatedDeliveryAddressInput }
  | { valid: false; error: string };

export function parseCoordinate(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const num = Number(trimmed);
  if (!Number.isFinite(num)) return null;
  return num;
}

export function validateDeliveryAddressDraft(draft: DeliveryAddressDraft): DraftValidationResult {
  const label = draft.label.trim();
  if (!label) {
    return { valid: false, error: "Address label is required (e.g., Home or Office)." };
  }
  const addressLine = draft.addressLine.trim();
  if (addressLine.length < 5) {
    return {
      valid: false,
      error: "Enter a complete street or area delivery address (at least 5 characters).",
    };
  }
  if (!draft.city.trim()) {
    return { valid: false, error: "Select a delivery city." };
  }
  const lat = parseCoordinate(draft.latInput);
  const lng = parseCoordinate(draft.lngInput);
  if (lat === null || lng === null) {
    return {
      valid: false,
      error: "Valid delivery coordinates are required. Use browser location, click the map grid, or enter latitude and longitude.",
    };
  }
  if (lat < -90 || lat > 90) {
    return { valid: false, error: "Latitude must be between -90 and 90." };
  }
  if (lng < -180 || lng > 180) {
    return { valid: false, error: "Longitude must be between -180 and 180." };
  }
  return {
    valid: true,
    value: {
      label,
      address_line: addressLine,
      city: draft.city.trim(),
      lat: Number(lat.toFixed(6)),
      lng: Number(lng.toFixed(6)),
    },
  };
}

/**
 * Convert an explicit user click (normX in [0,1] left->right, normY in [0,1] top->bottom)
 * into explicit coordinates within the city's geographic grid.
 */
export function pickPointFromGridClick(
  city: string,
  normX: number,
  normY: number,
): { lat: string; lng: string } | null {
  const bounds = CITY_COORDINATE_BOUNDS[city];
  if (!bounds) return null;
  const cx = Math.min(1, Math.max(0, normX));
  const cy = Math.min(1, Math.max(0, normY));
  const lng = bounds.minLng + cx * (bounds.maxLng - bounds.minLng);
  const lat = bounds.maxLat - cy * (bounds.maxLat - bounds.minLat);
  return {
    lat: lat.toFixed(4),
    lng: lng.toFixed(4),
  };
}
