import { NextResponse } from "next/server";
import { requireApiAdmin } from "@/lib/authz";
import { readTinaApiConfig, tinaApiConfigured } from "@/lib/tina-api-config";

export { tinaApiConfigured };

const MISSING =
  "Tina API is not configured. Set NEXT_PUBLIC_TINA_API_URL and ADMIN_SYNC_SECRET.";

/**
 * Forward a Tina Admin action to Railway.
 * The browser session is checked here. ADMIN_SYNC_SECRET stays on the server.
 */
export async function proxyTinaAdmin(
  path: string,
  init: { method: string; body?: unknown },
): Promise<NextResponse> {
  const auth = await requireApiAdmin();
  if (!auth.ok) return auth.response;

  const cfg = readTinaApiConfig();
  if (!cfg) {
    return NextResponse.json({ detail: MISSING }, { status: 503 });
  }

  try {
    const response = await fetch(`${cfg.apiUrl}${path}`, {
      method: init.method,
      headers: {
        Authorization: `Bearer ${cfg.secret}`,
        Accept: "application/json",
        ...(init.body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      cache: "no-store",
    });
    const result = await response.json().catch(() => ({}));
    return NextResponse.json(result, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        detail: `Could not reach Tina’s WhatsApp service: ${
          error instanceof Error ? error.message : "unknown error"
        }`,
      },
      { status: 502 },
    );
  }
}
