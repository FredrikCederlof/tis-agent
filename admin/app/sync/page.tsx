import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { AppShell, PageHeader } from "@/components/app-shell";
import { SyncPanel } from "@/components/sync-panel";
import { tinaApiConfigured } from "@/lib/tina-api-config";

export default async function SyncPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect("/login");

  const [{ data: documents }, { count }] = await Promise.all([
    supabase
      .from("documents")
      .select("title, source_type, drive_modified_time, created_at")
      .order("title"),
    supabase.from("unanswered_interactions").select("id", { count: "exact", head: true }),
  ]);

  return (
    <AppShell email={user.email || ""} unansweredCount={count ?? 0}>
      <PageHeader
        title="Knowledge sync"
        subtitle="Re-fetch public web and calendar sources into Supabase when the school updates them."
      />
      <SyncPanel documents={documents || []} configured={tinaApiConfigured()} />
    </AppShell>
  );
}
