/**
 * Thin, zero-dependency Streamable HTTP MCP client for the authenticated /mcp endpoint.
 * Token is passed in memory only — never persisted, logged, or placed in URLs.
 */

let rpcSeq = 1;

export class McpClientError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "McpClientError";
  }
}

export async function callMcpTool<T = unknown>(
  bearerToken: string,
  toolName: string,
  args: Record<string, unknown> = {},
): Promise<T> {
  const id = rpcSeq;
  rpcSeq += 1;

  const res = await fetch("/mcp", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${bearerToken}`,
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id,
      method: "tools/call",
      params: {
        name: toolName,
        arguments: args,
      },
    }),
  });

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    let msg = `MCP request failed (HTTP ${res.status})`;
    try {
      const parsed = JSON.parse(text) as { error?: { message?: string } };
      if (parsed.error?.message) msg = parsed.error.message;
    } catch {
      // keep default message
    }
    throw new McpClientError(msg);
  }

  const envelope = (await res.json()) as {
    error?: { message?: string };
    result?: {
      isError?: boolean;
      content?: { type?: string; text?: string }[];
      structuredContent?: T;
    };
  };

  if (envelope.error) {
    throw new McpClientError(envelope.error.message || "MCP protocol error");
  }

  const result = envelope.result;
  if (!result) {
    throw new McpClientError("Empty MCP tool response");
  }

  const firstText = result.content?.find((c) => c.type === "text")?.text;
  if (result.isError) {
    throw new McpClientError(firstText || `Tool '${toolName}' returned an error`);
  }

  if (result.structuredContent !== undefined) {
    return result.structuredContent;
  }

  if (firstText) {
    try {
      return JSON.parse(firstText) as T;
    } catch {
      return firstText as unknown as T;
    }
  }

  throw new McpClientError(`Tool '${toolName}' returned no content`);
}
