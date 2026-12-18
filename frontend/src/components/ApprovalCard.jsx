import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { StatusBadge, fmtDate } from "./ui.jsx";

/** One approval request. Pending ones show approve / reject controls. */
export default function ApprovalCard({ approval, onDecided, showTask = false }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const pending = approval.status === "pending";

  async function decide(approve) {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/approvals/${approval.id}/decision`, { approve, note: note.trim() || null });
      onDecided?.();
    } catch (e) {
      setError(e.message);
      onDecided?.(); // state may have changed (expired / decided elsewhere)
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={`rounded-lg border p-4 ${pending ? "border-amber-300 bg-amber-50" : "border-slate-200 bg-white"}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold text-slate-900">
          <code className="rounded bg-white/70 px-1.5 py-0.5 text-xs">{approval.action}</code>
          {showTask && (
            <Link to={`/tasks/${approval.task_id}`} className="ml-2 text-xs font-normal text-indigo-600 hover:underline">
              {approval.task_title || `Task #${approval.task_id}`}
            </Link>
          )}
        </div>
        <StatusBadge status={approval.status} />
      </div>
      {approval.reason && <p className="mt-2 text-sm text-slate-700">{approval.reason}</p>}
      <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap rounded bg-slate-900/90 p-2.5 text-xs text-slate-100">
        {JSON.stringify(approval.details, null, 2)}
      </pre>
      <div className="mt-2 text-xs text-slate-400">
        Requested {fmtDate(approval.created_at)}
        {approval.decided_at && ` · decided ${fmtDate(approval.decided_at)}`}
        {approval.note && ` · note: ${approval.note}`}
      </div>
      {error && <div className="mt-2 text-xs text-red-600">{error}</div>}
      {pending && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input className="input !w-auto min-w-[12rem] flex-1" placeholder="Optional note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
          <button className="btn-success" disabled={busy} onClick={() => decide(true)}>Approve</button>
          <button className="btn-danger" disabled={busy} onClick={() => decide(false)}>Reject</button>
        </div>
      )}
    </div>
  );
}
