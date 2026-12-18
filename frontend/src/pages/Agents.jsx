import { Link } from "react-router-dom";
import { api } from "../api.js";
import { usePoll } from "../hooks.js";
import { AGENT_COLORS, Card, ErrorNote, PageHeader, StatusBadge, fmtDate, fmtDuration } from "../components/ui.jsx";

export default function Agents() {
  const { data, error } = usePoll(() => api.get("/agents"), 3000);

  return (
    <>
      <PageHeader title="AI Agents" subtitle="Specialists coordinated by the Manager agent" />
      <ErrorNote error={error} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(data || []).map((a) => (
          <Card key={a.key}>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-3">
                <div className={`flex h-10 w-10 items-center justify-center rounded-lg text-sm font-bold ${AGENT_COLORS[a.key]}`}>
                  {a.name[0]}
                </div>
                <div>
                  <div className="text-sm font-semibold text-slate-900">{a.name}</div>
                  <StatusBadge status={a.status} />
                </div>
              </div>
            </div>
            <p className="mt-3 text-sm text-slate-600">{a.description}</p>
            {a.status === "working" && a.current_task_title && (
              <p className="mt-2 truncate rounded bg-blue-50 px-2 py-1 text-xs text-blue-700">Working on: {a.current_task_title}</p>
            )}
            <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-slate-50 p-2">
                <dd className="text-lg font-semibold text-slate-900">{a.tasks_completed}</dd>
                <dt className="text-[11px] text-slate-400">completed</dt>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <dd className="text-lg font-semibold text-slate-900">{a.success_rate === null ? "–" : `${a.success_rate}%`}</dd>
                <dt className="text-[11px] text-slate-400">success</dt>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <dd className="text-lg font-semibold text-slate-900">{fmtDuration(a.avg_seconds)}</dd>
                <dt className="text-[11px] text-slate-400">avg run</dt>
              </div>
            </dl>
            <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
              <span>Last active: {fmtDate(a.last_active_at)}</span>
              <Link to={`/logs?agent=${a.key}`} className="font-medium text-indigo-600 hover:underline">View logs</Link>
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}
