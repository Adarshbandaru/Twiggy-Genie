import assert from "node:assert/strict";
import test from "node:test";
import { callMcpTool, McpClientError } from "../src/mcpClient.ts";
import { formatInr, pickCuisineImage } from "../src/types.ts";

test("formatInr formats Indian Rupee amounts with tabular decimals", () => {
  assert.equal(formatInr("2575.50"), "₹2,575.50");
  assert.equal(formatInr(590), "₹590.00");
  assert.equal(formatInr("not-a-number"), "₹not-a-number");
});

test("pickCuisineImage maps cuisines to local extracted Stitch assets only", () => {
  assert.equal(pickCuisineImage("Burmese Khow Suey"), "/images/burma_khow_suey.jpg");
  assert.equal(pickCuisineImage("Sourdough Pizza"), "/images/sourdough_pizza.jpg");
  assert.equal(pickCuisineImage("South Indian Dosa"), "/images/masala_dosa.jpg");
  assert.equal(pickCuisineImage("Artisanal Ramen"), "/images/sesame_ramen.jpg");
  assert.ok(pickCuisineImage("Unknown Kitchen", 2).startsWith("/images/"));
});

test("callMcpTool sends Bearer header and parses structuredContent", async () => {
  const origFetch = globalThis.fetch;
  let capturedUrl = "";
  let capturedInit = null;

  globalThis.fetch = async (url, init) => {
    capturedUrl = String(url);
    capturedInit = init;
    return new Response(
      JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        result: { isError: false, structuredContent: { count: 2, restaurants: [] } },
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };

  try {
    const out = await callMcpTool("tok-mem-only", "search_restaurants", { city: "Bengaluru" });
    assert.equal(capturedUrl, "/mcp");
    assert.equal(capturedInit.headers.Authorization, "Bearer tok-mem-only");
    assert.deepEqual(out, { count: 2, restaurants: [] });
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("callMcpTool surfaces tool errors as McpClientError", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({
        jsonrpc: "2.0",
        id: 2,
        result: { isError: true, content: [{ type: "text", text: "DIET_VIOLATION: blocked" }] },
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );

  try {
    await assert.rejects(
      () => callMcpTool("tok-mem-only", "add_to_cart", { dish_id: "D0001", quantity: 1 }),
      (err) => err instanceof McpClientError && err.message.includes("DIET_VIOLATION"),
    );
  } finally {
    globalThis.fetch = origFetch;
  }
});
