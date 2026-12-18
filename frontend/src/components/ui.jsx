const STATUS_STYLES = {
  // tasks / subtasks / executions
  draft: "bg-slate-100 text-slate-600",
  pending: "bg-slate-100 text-slate-600",
  running: "bg-blue-100 text-blue-700",
  awaiting_approval: "bg-amber-100 text-amber-800",
  completed: "bg-emerald-100 text-emerald-700",
  failed: "bg-red-100 text-red-700",
  cancelled: "bg-slate-100 text-slate-500",
  skipped: "bg-slate-100 text-slate-500",
  // approvals
  approved: "bg-emerald-100 text-emerald-700",
  rejected: "bg-red-100 text-red-700",
  expired: "bg-slate-100 text-slate-500",
  // agents
  idle: "bg-slate-100 text-slate-600",
  working: "bg-blue-100 text-blue-700",
};

export function StatusBadge({ status }) {
  const label = (status || "").replace(/_/g, " ");
  const pulse = status === "running" || status === "working";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_STYLES[status] || "bg-slate-100 text-slate-600"}`}>
      {pulse && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />}
      {label}
    </span>
  );
}

export const AGENT_COLORS = {
  manager: "bg-violet-100 text-violet-700",
  research: "bg-sky-100 text-sky-700",
  analyst: "bg-teal-100 text-teal-700",
  report: "bg-orange-100 text-orange-700",
  quality: "bg-pink-100 text-pink-700",
  execution: "bg-amber-100 text-amber-800",
  user: "bg-slate-200 text-slate-700",
  system: "bg-slate-200 text-slate-700",
};

export function AgentTag({ agent }) {
  return (
    <span className={`inline-block rounded px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${AGENT_COLORS[agent] || "bg-slate-100 text-slate-600"}`}>
      {agent}
    </span>
  );
}

export function Card({ title, action, children, className = "" }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(title || action) && (
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          {action}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      <div className="flex items-center gap-2">{children}</div>
    </div>
  );
}

export function Stat({ label, value, hint, tone = "slate" }) {
  const tones = { slate: "text-slate-900", blue: "text-blue-600", amber: "text-amber-600", green: "text-emerald-600", red: "text-red-600" };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${tones[tone]}`}>{value}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}

export function Empty({ children }) {
  return <div className="py-8 text-center text-sm text-slate-400">{children}</div>;
}

export function ErrorNote({ error }) {
  return error ? <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</div> : null;
}

export function Spinner() {
  return <div className="h-5 w-5 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-600" />;
}

export function FullSpinner() {
  return (
    <div className="flex h-screen items-center justify-center">
      <Spinner />
    </div>
  );
}

// ---------- formatting ----------
export function fmtDate(iso) {
  if (!iso) return "–";
  return new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function fmtTime(iso) {
  return iso ? new Date(iso).toLocaleTimeString(undefined, { hour12: false }) : "";
}

export function fmtDuration(seconds) {
  if (seconds === null || seconds === undefined) return "–";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

export function taskDuration(t) {
  if (!t?.started_at) return null;
  const end = t.completed_at ? new Date(t.completed_at) : new Date();
  return (end - new Date(t.started_at)) / 1000;
}

export const isActive = (status) => ["pending", "running", "awaiting_approval"].includes(status);
