import { Link } from "react-router-dom";
import { api } from "../api.js";
import { usePoll } from "../hooks.js";
import {
  AgentTag, Card, Empty, ErrorNote, PageHeader, Stat, StatusBadge, fmtDate, fmtDuration, fmtTime, taskDuration,
} from "../components/ui.jsx";

export default function Dashboard() {
  const stats = usePoll(() => api.get("/stats"), 4000);
  const agents = usePoll(() => api.get("/agents"), 3000);
  const tasks = usePoll(() => api.get("/tasks", { limit: 8 }), 3000);
  const logs = usePoll(() => api.get("/logs", { limit: 12 }), 3000);

  const by = stats.data?.tasks.by_status || {};
  const running = (by.running || 0) + (by.pending || 0);

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Live overview of your agent crew">
        <Link to="/tasks" className="btn-primary">New task</Link>
      </PageHeader>
      <ErrorNote error={stats.error || agents.error || tasks.error} />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Stat label="Total tasks" value={stats.data?.tasks.total ?? "–"} />
        <Stat label="In progress" value={running} tone="blue" />
        <Stat label="Awaiting approval" value={by.awaiting_approval || 0} tone="amber" />
        <Stat label="Completed" value={by.completed || 0} tone="green" />
        <Stat label="Avg. duration" value={fmtDuration(stats.data?.avg_task_seconds)} hint={`${by.failed || 0} failed`} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Agents" className="lg:col-span-2" action={<Link to="/agents" className="text-xs font-medium text-indigo-600 hover:underline">Details</Link>}>
          <div className="grid gap-3 sm:grid-cols-2">
            {(agents.data || []).map((a) => (
              <div key={a.key} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-900">{a.name}</span>
                  <StatusBadge status={a.status} />
                </div>
                <div className="mt-1 truncate text-xs text-slate-500">
                  {a.status === "working" ? a.current_task_title || "Working…" : `${a.tasks_completed} runs completed`}
                </div>
                {a.success_rate !== null && (
                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${a.success_rate}%` }} />
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>

        <Card title="Recent activity" action={<Link to="/logs" className="text-xs font-medium text-indigo-600 hover:underline">All logs</Link>}>
          {logs.data?.length ? (
            <ul className="space-y-2.5">
              {logs.data.map((l) => (
                <li key={l.id} className="text-xs">
                  <div className="flex items-center gap-2">
                    <AgentTag agent={l.agent_key} />
                    <span className="text-slate-400">{fmtTime(l.created_at)}</span>
                  </div>
                  <div className={`mt-0.5 line-clamp-2 ${l.level === "error" ? "text-red-600" : l.level === "warning" ? "text-amber-700" : "text-slate-600"}`}>
                    {l.message}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>No activity yet.</Empty>
          )}
        </Card>
      </div>

      <Card title="Recent tasks" className="mt-6" action={<Link to="/tasks" className="text-xs font-medium text-indigo-600 hover:underline">All tasks</Link>}>
        {tasks.data?.length ? (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-400">
                <th className="pb-2 font-medium">Task</th>
                <th className="pb-2 font-medium">Status</th>
                <th className="hidden pb-2 font-medium sm:table-cell">Created</th>
                <th className="hidden pb-2 text-right font-medium sm:table-cell">Duration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tasks.data.map((t) => (
                <tr key={t.id}>
                  <td className="max-w-xs truncate py-2.5 pr-4">
                    <Link to={`/tasks/${t.id}`} className="font-medium text-slate-800 hover:text-indigo-600">{t.title}</Link>
                  </td>
                  <td className="py-2.5"><StatusBadge status={t.status} /></td>
                  <td className="hidden py-2.5 text-slate-500 sm:table-cell">{fmtDate(t.created_at)}</td>
                  <td className="hidden py-2.5 text-right text-slate-500 sm:table-cell">{fmtDuration(taskDuration(t))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <Empty>No tasks yet. <Link to="/tasks" className="text-indigo-600 hover:underline">Create your first task.</Link></Empty>
        )}
      </Card>
    </>
  );
}
