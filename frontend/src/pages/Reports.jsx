import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import ReportView from "../components/ReportView.jsx";
import { Card, Empty, ErrorNote, PageHeader, Spinner, fmtDate } from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

export default function Reports() {
  const list = usePoll(() => api.get("/reports"), 8000);
  const [selected, setSelected] = useState(null);
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (selected === null && list.data?.length) setSelected(list.data[0].id);
  }, [list.data, selected]);

  useEffect(() => {
    if (selected === null) return;
    setReport(null);
    api.get(`/reports/${selected}`).then(setReport).catch((e) => setError(e.message));
  }, [selected]);

  return (
    <>
      <PageHeader title="Reports & Analytics" subtitle="Every report is stored with its quality review." />
      <ErrorNote error={list.error || error} />
      {list.data && list.data.length === 0 ? (
        <Card><Empty>No reports yet. Run a task to generate one.</Empty></Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="All reports" className="lg:col-span-1 self-start">
            <ul className="-my-2 divide-y divide-slate-100">
              {(list.data || []).map((r) => (
                <li key={r.id}>
                  <button onClick={() => setSelected(r.id)} className={`w-full py-3 text-left ${selected === r.id ? "text-indigo-700" : "text-slate-700"}`}>
                    <div className="line-clamp-2 text-sm font-medium">{r.title}</div>
                    <div className="mt-0.5 text-xs text-slate-400">
                      {fmtDate(r.created_at)}
                      {r.quality_score !== null && ` · quality ${r.quality_score.toFixed(1)}/10`}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          <Card className="lg:col-span-2">
            {report ? (
              <>
                <div className="mb-3 text-xs text-slate-400">From <Link to={`/tasks/${report.task_id}`} className="text-indigo-600 hover:underline">task #{report.task_id}</Link> · {fmtDate(report.created_at)}</div>
                <ReportView report={report} />
              </>
            ) : <div className="flex justify-center py-10"><Spinner /></div>}
          </Card>
        </div>
      )}
    </>
  );
}
