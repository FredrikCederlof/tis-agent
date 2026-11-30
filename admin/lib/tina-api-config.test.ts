import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";
import { readTinaApiConfig, tinaApiConfigured } from "./tina-api-config.ts";

const CLIENT_FILES = [
  "components/knowledge-editor.tsx",
  "components/sync-panel.tsx",
  "app/knowledge/new/page.tsx",
  "app/knowledge/[id]/page.tsx",
  "app/sync/page.tsx",
];

describe("tina API config", () => {
  it("stays unset until both the Railway URL and the server secret exist", () => {
    const previousUrl = process.env.NEXT_PUBLIC_TINA_API_URL;
    const previousSecret = process.env.ADMIN_SYNC_SECRET;
    process.env.NEXT_PUBLIC_TINA_API_URL = "https://tina.example";
    delete process.env.ADMIN_SYNC_SECRET;
    assert.equal(readTinaApiConfig(), null);
    assert.equal(tinaApiConfigured(), false);

    process.env.ADMIN_SYNC_SECRET = "  server-only-secret  ";
    const cfg = readTinaApiConfig();
    assert.ok(cfg);
    assert.equal(cfg.apiUrl, "https://tina.example");
    assert.equal(cfg.secret, "server-only-secret");
    assert.equal(tinaApiConfigured(), true);

    if (previousUrl === undefined) delete process.env.NEXT_PUBLIC_TINA_API_URL;
    else process.env.NEXT_PUBLIC_TINA_API_URL = previousUrl;
    if (previousSecret === undefined) delete process.env.ADMIN_SYNC_SECRET;
    else process.env.ADMIN_SYNC_SECRET = previousSecret;
  });
});

describe("admin client does not receive the sync secret", () => {
  it("keeps ADMIN_SYNC_SECRET off Knowledge Hub and sync UI props", () => {
    for (const relative of CLIENT_FILES) {
      const text = readFileSync(new URL(`../${relative}`, import.meta.url), "utf8");
      assert.equal(
        text.includes("syncSecret"),
        false,
        `${relative} still passes the sync secret into the browser`,
      );
      assert.equal(
        text.includes("Bearer ${"),
        false,
        `${relative} still attaches a bearer token in the browser`,
      );
    }
  });
});
