import { NextResponse } from "next/server";
import { proxyTinaAdmin } from "@/lib/tina-admin-proxy";

/** Create a Knowledge Hub article. Session stays here; the sync secret does not. */
export async function POST(request: Request) {
  const payload = await request.json().catch(() => null);
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return NextResponse.json({ detail: "Invalid JSON" }, { status: 400 });
  }
  return proxyTinaAdmin("/admin/knowledge", { method: "POST", body: payload });
}
