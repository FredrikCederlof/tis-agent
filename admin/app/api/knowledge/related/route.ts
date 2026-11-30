import { proxyTinaAdmin } from "@/lib/tina-admin-proxy";

/** Similar-article warning before create. */
export async function GET(request: Request) {
  const q = new URL(request.url).searchParams.get("q")?.trim() || "";
  const params = new URLSearchParams({ q });
  return proxyTinaAdmin(`/admin/knowledge/related?${params.toString()}`, { method: "GET" });
}
