import { api } from "../api.js";
import ApprovalCard from "../components/ApprovalCard.jsx";
import { Card, Empty, ErrorNote, PageHeader } from "../components/ui.jsx";
import { usePoll } from "../hooks.js";

export default function Approvals() {
  const { data, error, reload } = usePoll(() => api.get("/approvals", { limit: 200 }), 3000);
  const pending = (data || []).filter((a) => a.status === "pending");
  const history = (data || []).filter((a) => a.status !== "pending");

  return (
    <>
      <PageHeader title="Approvals" subtitle="Sensitive operations pause here until you approve or reject them. Every decision is kept as an audit trail." />
      <ErrorNote error={error} />
      <Card title={`Waiting for your decision (${pending.length})`}>
        {pending.length ? (
          <div className="space-y-3">{pending.map((a) => <ApprovalCard key={a.id} approval={a} showTask onDecided={reload} />)}</div>
        ) : (
          <Empty>Nothing needs your approval right now.</Empty>
        )}
      </Card>
      <Card title="Audit history" className="mt-6">
        {history.length ? (
          <div className="space-y-3">{history.map((a) => <ApprovalCard key={a.id} approval={a} showTask />)}</div>
        ) : (
          <Empty>No past decisions.</Empty>
        )}
      </Card>
    </>
  );
}
