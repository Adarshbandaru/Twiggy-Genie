import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import {
  CITY_COORDINATE_BOUNDS,
  getCoordinateSourceLabel,
  pickPointFromGridClick,
  validateDeliveryAddressDraft,
} from "../src/addressValidation.ts";

test("validateDeliveryAddressDraft rejects missing coordinates without fabricating defaults", () => {
  const res = validateDeliveryAddressDraft({
    label: "Home",
    addressLine: "Flat 4B, Marine Drive",
    city: "Mumbai",
    latInput: "",
    lngInput: "",
  });
  assert.equal(res.valid, false);
  if (!res.valid) {
    assert.match(res.error, /coordinates are required/i);
  }
});

test("validateDeliveryAddressDraft rejects out-of-range and non-numeric coordinates", () => {
  const badLat = validateDeliveryAddressDraft({
    label: "Home",
    addressLine: "12 Connaught Place",
    city: "Delhi",
    latInput: "95.0",
    lngInput: "77.2167",
  });
  assert.equal(badLat.valid, false);

  const badLng = validateDeliveryAddressDraft({
    label: "Home",
    addressLine: "12 Connaught Place",
    city: "Delhi",
    latInput: "28.6315",
    lngInput: "-185.0",
  });
  assert.equal(badLng.valid, false);

  const badText = validateDeliveryAddressDraft({
    label: "Home",
    addressLine: "   ",
    city: "Mumbai",
    latInput: "19.076",
    lngInput: "72.8777",
  });
  assert.equal(badText.valid, false);
});

test("validateDeliveryAddressDraft accepts valid multi-city addresses and coordinates", () => {
  const mumbai = validateDeliveryAddressDraft({
    label: "Office",
    addressLine: "Suite 10, Nariman Point",
    city: "Mumbai",
    latInput: "18.9256",
    lngInput: "72.8242",
  });
  assert.equal(mumbai.valid, true);
  if (mumbai.valid) {
    assert.equal(mumbai.value.city, "Mumbai");
    assert.equal(mumbai.value.lat, 18.9256);
    assert.equal(mumbai.value.lng, 72.8242);
  }
});

test("pickPointFromGridClick maps click inside selected city bounds (never Bengaluru for Delhi/Mumbai)", () => {
  const delhi = pickPointFromGridClick("Delhi", 0.5, 0.5);
  assert.ok(delhi);
  const lat = Number(delhi.lat);
  const lng = Number(delhi.lng);
  const b = CITY_COORDINATE_BOUNDS.Delhi;
  assert.ok(lat >= b.minLat && lat <= b.maxLat);
  assert.ok(lng >= b.minLng && lng <= b.maxLng);
  assert.notEqual(Math.round(lat), 13);
});

test("getCoordinateSourceLabel clearly distinguishes geolocation, city_grid, manual_entry, and none", () => {
  assert.match(getCoordinateSourceLabel("device_geolocation"), /Browser geolocation/i);
  assert.match(getCoordinateSourceLabel("city_grid"), /Approximate city grid/i);
  assert.match(getCoordinateSourceLabel("manual_entry"), /Manual coordinates/i);
  assert.match(getCoordinateSourceLabel(null), /No coordinates selected/i);
});

test("Discovery search and sort controls have explicit id and name attributes", () => {
  const source = readFileSync(new URL("../src/screens/DiscoveryScreen.tsx", import.meta.url), "utf8");
  assert.match(source, /id="discovery-search"/);
  assert.match(source, /name="restaurant_search"/);
  assert.match(source, /id="discovery-sort"/);
  assert.match(source, /name="restaurant_sort"/);
});
