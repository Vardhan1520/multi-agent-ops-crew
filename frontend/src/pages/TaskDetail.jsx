import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import ApprovalCard from "../components/ApprovalCard.jsx";
import ReportView from "../components/ReportView.jsx";
import {
  AgentTag, Card, Empty, ErrorNote, PageHeader, Spinner, StatusBadge, fmtDuration, fmtTime, isActive, taskDuration,
} from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

export default function TaskDetail() {
  const { id } = useParams();
  const [ms, setMs] = useState(2000);
  const detail = usePoll(() => api.get(`/tasks/${id}`), ms, [id]);
  const logs = usePoll(() => api.get(`/tasks/${id}/logs`, { limit: 500 }), ms, [id]);
  const convo = usePoll(() => api.get(`/tasks/${id}/conversations`), ms + 1000, [id]);
  const [actionError, setActionError] = useState(null);
  const logBox = useRef(null);

  const task = detail.data?.task;
  const active = task ? isActive(task.status) : true;

  // Poll fast while the task is active, slowly afterwards.
  useEffect(() => setMs(active ? 2000 : 15000), [active]);

  // Keep the log view pinned to the newest line.
  useEffect(() => {
    if (logBox.current) logBox.current.scrollTop = logBox.current.scrollHeight;
  }, [logs.data?.length]);

  async function cancel() {
    if (!window.confirm("Cancel this task?")) return;
    setActionError(null);
    try {
      await api.post(`/tasks/${id}/cancel`);
      detail.reload();
    } catch (e) {
      setActionError(e.message);
    }
  }

  if (detail.error && !detail.data) {
    return (
      <>
        <ErrorNote error={detail.error} />
        <Link to="/tasks" className="text-sm text-indigo-600 hover:underline">← Back to tasks</Link>
      </>
    );
  }
  if (!task) return <div className="flex justify-center py-20"><Spinner /></div>;

  const { subtasks, executions, approvals, report } = detail.data;
  const pending = approvals.filter((a) => a.status === "pending");

  return (
    <>
      <Link to="/tasks" className="text-xs text-slate-400 hover:text-indigo-600">← All tasks</Link>
      <PageHeader title={task.title} subtitle={`Task #${task.id}${taskDuration(task) !== null ? ` · ${fmtDuration(taskDuration(task))}` : ""}`}>
        <StatusBadge status={task.status} />
        {active && <button onClick={cancel} className="btn-danger">Cancel</button>}
      </PageHeader>
      <ErrorNote error={actionError || (task.error && `Task failed: ${task.error}`)} />

      <Card title="Request">
        <p className="whitespace-pre-wrap text-sm text-slate-700">{task.prompt}</p>
      </Card>

      {pending.length > 0 && (
        <div className="mt-6 space-y-3">
          <h2 className="text-sm font-semibold text-amber-800">Human approval required</h2>
          {pending.map((a) => <ApprovalCard key={a.id} approval={a} onDecided={detail.reload} />)}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Agent pipeline">
          {subtasks.length ? (
            <ol className="space-y-4">
              {subtasks.map((s) => (
                <li key={s.id} className="flex gap-3">
                  <div className="mt-0.5">
                    {s.status === "running" || s.status === "awaiting_approval" ? <Spinner /> : (
                      <div className={`h-5 w-5 rounded-full text-center text-[11px] font-bold leading-5 text-white ${
                        s.status === "completed" ? "bg-emerald-500" : s.status === "failed" ? "bg-red-500" : "bg-slate-300"}`}>
                        {s.status === "completed" ? "✓" : s.status === "failed" ? "!" : ""}
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <AgentTag agent={s.agent_key} />
                      <StatusBadge status={s.status} />
                    </div>
                    <div className="mt-1 text-xs text-slate-500">{s.instruction}</div>
                    {s.output?.summary && <div className="mt-1 line-clamp-3 text-xs text-slate-700">{s.output.summary}</div>}
                    {s.error && <div className="mt-1 text-xs text-red-600">{s.error}</div>}
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <Empty>Waiting for the Manager agent to start…</Empty>
          )}
        </Card>

        <Card title="Live agent log" action={active && <span className="text-xs text-blue-600">● live</span>}>
          <div ref={logBox} className="h-80 overflow-y-auto rounded-lg bg-slate-900 p-3 font-mono text-[11px] leading-relaxed">
            {logs.data?.length ? logs.data.map((l) => (
              <div key={l.id} className={l.level === "error" ? "text-red-400" : l.level === "warning" ? "text-amber-300" : "text-slate-200"}>
                <span className="text-slate-500">{fmtTime(l.created_at)}</span>{" "}
                <span className="font-semibold text-indigo-300">{l.agent_key}</span> {l.message}
              </div>
            )) : <span className="text-slate-500">No log entries yet.</span>}
          </div>
        </Card>
      </div>

      {executions.length > 0 && (
        <Card title="Executions" className="mt-6">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400">
                <tr><th className="pb-2 font-medium">Action</th><th className="pb-2 font-medium">Parameters</th><th className="pb-2 font-medium">Approval</th><th className="pb-2 font-medium">Status</th><th className="pb-2 font-medium">Result</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 align-top">
                {executions.map((e) => (
                  <tr key={e.id}>
                    <td className="py-2 pr-3 font-medium"><code>{e.action}</code></td>
                    <td className="max-w-[16rem] truncate py-2 pr-3 text-slate-500" title={JSON.stringify(e.params)}>{JSON.stringify(e.params)}</td>
                    <td className="py-2 pr-3">{e.requires_approval ? "required" : "not needed"}</td>
                    <td className="py-2 pr-3"><StatusBadge status={e.status} /></td>
                    <td className="max-w-[16rem] truncate py-2 text-slate-500" title={JSON.stringify(e.result)}>{e.result ? JSON.stringify(e.result) : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {approvals.filter((a) => a.status !== "pending").length > 0 && (
        <Card title="Approval history" className="mt-6">
          <div className="space-y-3">
            {approvals.filter((a) => a.status !== "pending").map((a) => <ApprovalCard key={a.id} approval={a} />)}
          </div>
        </Card>
      )}

      <Card title="Agent-to-agent messages" className="mt-6">
        {convo.data?.length ? (
          <ul className="space-y-3">
            {convo.data.map((c) => (
              <li key={c.id} className="text-sm">
                <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
                  <AgentTag agent={c.sender} /> → <AgentTag agent={c.recipient} />
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase">{c.kind.replace("_", " ")}</span>
                  <span>{fmtTime(c.created_at)}</span>
                </div>
                <div className="mt-1 line-clamp-4 whitespace-pre-wrap text-slate-700">{c.content}</div>
              </li>
            ))}
          </ul>
        ) : (
          <Empty>No messages yet.</Empty>
        )}
      </Card>

      <Card title="Report" className="mt-6">
        {report ? <ReportView report={report} /> : (
          <Empty>{active ? "The report will appear here when the Quality agent signs off." : "No report was produced."}</Empty>
        )}
      </Card>
    </>
  );
}
