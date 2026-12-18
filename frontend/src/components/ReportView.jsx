import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function downloadMarkdown(report) {
  const blob = new Blob([report.content_md], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${report.title.replace(/[^\w\- ]+/g, "").trim().replace(/\s+/g, "-").slice(0, 60) || "report"}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ReportView({ report }) {
  const q = report.quality_notes || {};
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs">
          {report.quality_score !== null && (
            <span className={`rounded-full px-2.5 py-0.5 font-medium ${report.quality_passed ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"}`}>
              Quality {report.quality_score.toFixed(1)}/10 {report.quality_passed ? "· passed" : "· open issues"}
            </span>
          )}
        </div>
        <button className="btn-secondary !py-1 text-xs" onClick={() => downloadMarkdown(report)}>Download .md</button>
      </div>
      {!report.quality_passed && q.issues?.length > 0 && (
        <ul className="mb-4 list-disc rounded-lg bg-amber-50 py-2 pl-8 pr-3 text-xs text-amber-900">
          {q.issues.map((i, n) => <li key={n}>{i}</li>)}
        </ul>
      )}
      <div className="md">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{report.content_md}</ReactMarkdown>
      </div>
    </div>
  );
}
