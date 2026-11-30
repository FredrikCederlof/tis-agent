import { NextResponse } from "next/server";
import { proxyTinaAdmin } from "@/lib/tina-admin-proxy";

type Params = { params: { id: string } };

/** Archive a Hub article and drop it from retrieval. */
export async function POST(request: Request, { params }: Params) {
  const entryId = params.id?.trim();
  if (!entryId) {
    return NextResponse.json({ detail: "Article id required." }, { status: 400 });
  }
  const payload = await request.json().catch(() => ({}));
  const body =
    payload && typeof payload === "object" && !Array.isArray(payload) ? payload : {};
  return proxyTinaAdmin(`/admin/knowledge/${encodeURIComponent(entryId)}/archive`, {
    method: "POST",
    body,
  });
}
