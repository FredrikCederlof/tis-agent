/** Server-only Railway target. Callers must not send `secret` to the browser. */

export function readTinaApiConfig(): { apiUrl: string; secret: string } | null {
  const apiUrl = (process.env.NEXT_PUBLIC_TINA_API_URL || "").replace(/\/$/, "");
  const secret = (process.env.ADMIN_SYNC_SECRET || "").trim();
  if (!apiUrl || !secret) return null;
  return { apiUrl, secret };
}

/** True when the server can call Railway. Never exposes the secret. */
export function tinaApiConfigured(): boolean {
  return readTinaApiConfig() !== null;
}
