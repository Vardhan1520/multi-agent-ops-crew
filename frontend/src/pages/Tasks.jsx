import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { usePoll } from "../hooks.js";
import { Card, Empty, ErrorNote, PageHeader, StatusBadge, fmtDate, fmtDuration, taskDuration } from "../components/ui.jsx";

const EXAMPLES = [
  "Analyze my company's monthly sales, identify problems, prepare a report, and suggest improvements.",
  "Analyze sales by region and product, then flag the worst performing product for review.",
  "Review last month's performance and create a follow-up task to re-check the numbers.",
];
const FILTERS = ["all", "running", "awaiting_approval", "completed", "failed", "draft"];

export default function Tasks() {
  const navigate = useNavigate();
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState("all");
  const list = usePoll(() => api.get("/tasks", { status: filter === "all" ? "" : filter, limit: 100 }), 3000, [filter]);

  async function create(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const task = await api.post("/tasks", { prompt });
      navigate(`/tasks/${task.id}`);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  async function runDraft(id) {
    try {
      await api.post(`/tasks/${id}/run`);
      navigate(`/tasks/${id}`);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <PageHeader title="Tasks" subtitle="Describe what you need. The Manager agent plans the work and assigns specialists." />

      <Card title="New task">
        <form onSubmit={create} className="space-y-3">
          <ErrorNote error={error} />
          <textarea
            className="input min-h-[110px] resize-y"
            placeholder="e.g. Analyze my company's monthly sales, identify problems, prepare a report, and suggest improvements."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            minLength={5}
            maxLength={5000}
            required
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((ex, i) => (
                <button key={i} type="button" onClick={() => setPrompt(ex)} className="rounded-full border border-slate-200 px-3 py-1 text-xs text-slate-600 hover:bg-slate-50">
                  Example {i + 1}
                </button>
              ))}
            </div>
            <button className="btn-primary" disabled={busy || prompt.trim().length < 5}>
              {busy ? "Starting…" : "Run task"}
            </button>
          </div>
        </form>
      </Card>

      <div className="mt-6 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3 py-1 text-xs font-medium capitalize ${filter === f ? "bg-indigo-600 text-white" : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"}`}
          >
            {f.replace("_", " ")}
          </button>
        ))}
      </div>

      <Card className="mt-3">
        <ErrorNote error={list.error} />
        {list.data?.length ? (
          <ul className="divide-y divide-slate-100">
            {list.data.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-4 py-3">
                <div className="min-w-0">
                  <Link to={`/tasks/${t.id}`} className="block truncate text-sm font-medium text-slate-800 hover:text-indigo-600">{t.title}</Link>
                  <div className="mt-0.5 text-xs text-slate-400">
                    #{t.id} · {fmtDate(t.created_at)}
                    {taskDuration(t) !== null && ` · ${fmtDuration(taskDuration(t))}`}
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  {t.status === "draft" && <button onClick={() => runDraft(t.id)} className="btn-secondary !py-1 text-xs">Run</button>}
                  <StatusBadge status={t.status} />
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <Empty>No tasks match this filter.</Empty>
        )}
      </Card>
    </>
  );
}
