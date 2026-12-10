import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History } from "lucide-react";
import { executionsApi } from "../api/client";
import { fmtDuration, usePolling } from "../hooks";
import { isActive, type Execution } from "../types";
import StatusBadge from "../components/StatusBadge";

const FILTERS = ["", "success", "failed", "running", "stopped", "cancelled"];

export default function ExecutionsPage() {
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(
    () => executionsApi.list({ limit: 200, status: status || undefined }).then(setExecutions).finally(() => setLoading(false)),
    [status]
  );
  useEffect(() => { load(); }, [load]);
  usePolling(load, 3000, executions.some((e) => isActive(e.status)));

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>;
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-end justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Executions</h1>
          <p className="text-slate-500 text-sm mt-0.5">{executions.length} execution{executions.length !== 1 ? "s" : ""}</p>
        </div>
        <div className="flex gap-1.5 flex-wrap">
          {FILTERS.map((f) => (
            <button
              key={f || "all"}
              onClick={() => setStatus(f)}
              className={`px-3 py-1.5 text-xs rounded-full border transition-colors ${status === f ? "bg-blue-600 border-blue-600 text-white" : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50"}`}
            >
              {f || "all"}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        {executions.length === 0 ? (
          <div className="p-16 text-center">
            <History className="w-8 h-8 mx-auto text-slate-300 mb-2" />
            <p className="text-slate-400 text-sm">No executions{status ? ` with status “${status}”` : " yet"}</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50">
                  {["Workflow", "Status", "Trigger", "Duration", "Date"].map((h, i) => (
                    <th key={h} className={`text-left ${i === 0 ? "px-5" : "px-4"} py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide`}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {executions.map((exec) => (
                  <tr key={exec.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3.5 font-medium">
                      <Link to={`/executions/${exec.id}`} className="text-slate-900 hover:text-blue-600 transition-colors">
                        {exec.workflow_name || "Deleted workflow"}
                      </Link>
                    </td>
                    <td className="px-4 py-3.5"><StatusBadge status={exec.status} size="sm" /></td>
                    <td className="px-4 py-3.5 text-slate-500">{exec.trigger}</td>
                    <td className="px-4 py-3.5 text-slate-500 tabular-nums">{fmtDuration(exec.duration_ms) ?? "—"}</td>
                    <td className="px-4 py-3.5 text-slate-400">{new Date(exec.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
