import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { Card, ErrorNote, PageHeader } from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

function Row({ label, value, hint }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 py-2.5">
      <div>
        <div className="text-sm text-slate-700">{label}</div>
        {hint && <div className="text-xs text-slate-400">{hint}</div>}
      </div>
      <div className="text-sm font-medium text-slate-900">{value}</div>
    </div>
  );
}

export default function Settings() {
  const { user } = useAuth();
  const info = usePoll(() => api.get("/settings/info"), 30000);
  const s = info.data;

  return (
    <>
      <PageHeader title="Settings" subtitle="Account and system configuration (server settings are changed via environment variables)." />
      <ErrorNote error={info.error} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Account">
          <div className="divide-y divide-slate-100">
            <Row label="Name" value={user?.name} />
            <Row label="Email" value={user?.email} />
            <Row label="Member since" value={user ? new Date(user.created_at).toLocaleDateString() : ""} />
          </div>
        </Card>
        <Card title="System">
          {s ? (
            <div className="divide-y divide-slate-100">
              <Row
                label="AI mode"
                value={s.llm_mode === "openai" ? `OpenAI · ${s.model}` : "Demo (no API key)"}
                hint={s.llm_mode === "demo" ? "Agents use deterministic logic. Set OPENAI_API_KEY to use a real LLM." : undefined}
              />
              <Row label="Task runner" value={s.task_runner} />
              <Row label="Knowledge base (ChromaDB)" value={s.vector_store ? "connected" : "unavailable"} />
              <Row label="Email sending (SMTP)" value={s.email_configured ? "configured" : "not configured (emails are simulated)"} />
              <Row label="Approval timeout" value={`${Math.round(s.approval_timeout_seconds / 60)} min`} />
              <Row label="Quality threshold" value={`${s.quality_threshold} / 10`} hint={`Up to ${s.max_report_retries} automatic revision(s)`} />
            </div>
          ) : null}
        </Card>
      </div>
    </>
  );
}
