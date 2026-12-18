import { Link } from "react-router-dom";
import { api } from "../api.js";
import { Card, Empty, ErrorNote, PageHeader, Stat, StatusBadge, fmtDate } from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

const LABELS = {
  tasks: "tasks",
  subtasks: "subtasks",
  agent_logs: "agent_logs",
  conversations: "conversations",
  executions: "executions",
  approvals: "approvals",
  reports: "reports",
  sales_records: "sales_records (demo data)",
};

export default function DatabaseActivity() {
  const stats = usePoll(() => api.get("/stats"), 5000);
  const execs = usePoll(() => api.get("/executions", { limit: 50 }), 4000);

  return (
    <>
      <PageHeader title="Database Activity" subtitle="Everything your agents do is persisted in PostgreSQL and survives restarts." />
      <ErrorNote error={stats.error || execs.error} />

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {Object.entries(stats.data?.table_counts || {}).map(([k, v]) => (
          <Stat key={k} label={LABELS[k] || k} value={v.toLocaleString()} />
        ))}
      </div>

      <Card title="Execution history" className="mt-6">
        {execs.data?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400">
                <tr><th className="pb-2 font-medium">When</th><th className="pb-2 font-medium">Task</th><th className="pb-2 font-medium">Action</th><th className="pb-2 font-medium">Approval</th><th className="pb-2 font-medium">Status</th><th className="pb-2 font-medium">Result</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 align-top">
                {execs.data.map((e) => (
                  <tr key={e.id}>
                    <td className="whitespace-nowrap py-2 pr-3 text-slate-400">{fmtDate(e.created_at)}</td>
                    <td className="py-2 pr-3"><Link to={`/tasks/${e.task_id}`} className="text-indigo-600 hover:underline">#{e.task_id}</Link></td>
                    <td className="py-2 pr-3"><code>{e.action}</code></td>
                    <td className="py-2 pr-3">{e.requires_approval ? "required" : "–"}</td>
                    <td className="py-2 pr-3"><StatusBadge status={e.status} /></td>
                    <td className="max-w-xs truncate py-2 text-slate-500" title={JSON.stringify(e.result)}>{e.result ? JSON.stringify(e.result) : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty>No operations have been executed yet.</Empty>
        )}
      </Card>
    </>
  );
}
