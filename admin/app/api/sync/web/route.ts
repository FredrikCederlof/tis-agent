import { proxyTinaAdmin } from "@/lib/tina-admin-proxy";

/** Re-fetch public web and calendar sources. Secret stays on the server. */
export async function POST() {
  return proxyTinaAdmin("/admin/sync/web", { method: "POST" });
}
