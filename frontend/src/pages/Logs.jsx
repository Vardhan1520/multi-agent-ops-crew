import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { AgentTag, Card, Empty, ErrorNote, PageHeader, fmtDate } from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

const AGENTS = ["manager", "research", "analyst", "report", "quality", "execution"];

export default function Logs() {
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState("messages");
  const agent = params.get("agent") || "";
  const level = params.get("level") || "";
  const taskId = params.get("task") || "";

  const setFilter = (k, v) => {
    const next = new URLSearchParams(params);
    v ? next.set(k, v) : next.delete(k);
    setParams(next);
  };

  const logs = usePoll(() => api.get("/logs", { agent, level, task_id: taskId, limit: 300 }), 3000, [agent, level, taskId]);
  const convo = usePoll(() => api.get("/conversations", { task_id: taskId, limit: 300 }), 3000, [taskId]);

  return (
    <>
      <PageHeader title="Communication Logs" subtitle="What the agents said to each other, and what each one did." />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex rounded-lg border border-slate-200 bg-white p-0.5">
          {[["messages", "Agent messages"], ["activity", "Activity log"]].map(([k, label]) => (
            <button key={k} onClick={() => setTab(k)} className={`rounded-md px-3 py-1.5 text-xs font-medium ${tab === k ? "bg-indigo-600 text-white" : "text-slate-600"}`}>{label}</button>
          ))}
        </div>
        {tab === "activity" && (
          <>
            <select className="input !w-auto" value={agent} onChange={(e) => setFilter("agent", e.target.value)}>
              <option value="">All agents</option>
              {AGENTS.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
            <select className="input !w-auto" value={level} onChange={(e) => setFilter("level", e.target.value)}>
              <option value="">All levels</option>
              <option value="info">info</option>
              <option value="warning">warning</option>
              <option value="error">error</option>
            </select>
          </>
        )}
        {taskId && (
          <button className="btn-secondary !py-1 text-xs" onClick={() => setFilter("task", "")}>Task #{taskId} ✕</button>
        )}
      </div>

      <ErrorNote error={logs.error || convo.error} />

      {tab === "messages" ? (
        <Card>
          {convo.data?.length ? (
            <ul className="divide-y divide-slate-100">
              {convo.data.map((c) => (
                <li key={c.id} className="py-3">
                  <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
                    <AgentTag agent={c.sender} /> → <AgentTag agent={c.recipient} />
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase">{c.kind.replace("_", " ")}</span>
                    <span>{fmtDate(c.created_at)}</span>
                    {c.task_id && <Link to={`/tasks/${c.task_id}`} className="text-indigo-600 hover:underline">task #{c.task_id}</Link>}
                  </div>
                  <div className="mt-1 line-clamp-4 whitespace-pre-wrap text-sm text-slate-700">{c.content}</div>
                </li>
              ))}
            </ul>
          ) : <Empty>No messages yet.</Empty>}
        </Card>
      ) : (
        <Card>
          {logs.data?.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400"><tr><th className="pb-2 font-medium">Time</th><th className="pb-2 font-medium">Agent</th><th className="pb-2 font-medium">Task</th><th className="pb-2 font-medium">Message</th></tr></thead>
                <tbody className="divide-y divide-slate-100 align-top">
                  {logs.data.map((l) => (
                    <tr key={l.id}>
                      <td className="whitespace-nowrap py-2 pr-3 text-slate-400">{fmtDate(l.created_at)}</td>
                      <td className="py-2 pr-3"><AgentTag agent={l.agent_key} /></td>
                      <td className="py-2 pr-3">{l.task_id && <Link to={`/tasks/${l.task_id}`} className="text-indigo-600 hover:underline">#{l.task_id}</Link>}</td>
                      <td className={`py-2 ${l.level === "error" ? "text-red-600" : l.level === "warning" ? "text-amber-700" : "text-slate-700"}`}>{l.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Empty>No log entries match.</Empty>}
        </Card>
      )}
    </>
  );
}
