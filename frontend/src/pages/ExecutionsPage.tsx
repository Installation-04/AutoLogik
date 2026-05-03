import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History } from "lucide-react";
import { executionsApi } from "../api/client";
import type { Execution } from "../types";
import StatusBadge from "../components/StatusBadge";

function fmt(ms: number | undefined) {
  if (ms == null) return "—";
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export default function ExecutionsPage() {
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    executionsApi.list(200).then(setExecutions).finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>;
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Executions</h1>
        <p className="text-slate-500 text-sm mt-0.5">
          {executions.length} total execution{executions.length !== 1 ? "s" : ""}
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        {executions.length === 0 ? (
          <div className="p-16 text-center">
            <History className="w-8 h-8 mx-auto text-slate-300 mb-2" />
            <p className="text-slate-400 text-sm">No executions yet</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50">
                  <th className="text-left px-5 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    Workflow
                  </th>
                  <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    Status
                  </th>
                  <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    Trigger
                  </th>
                  <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    Duration
                  </th>
                  <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                    Date
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {executions.map((exec) => (
                  <tr key={exec.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3.5 font-medium">
                      <Link
                        to={`/executions/${exec.id}`}
                        className="text-slate-900 hover:text-blue-600 transition-colors"
                      >
                        {exec.workflow_name || "Unknown Workflow"}
                      </Link>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={exec.status} size="sm" />
                    </td>
                    <td className="px-4 py-3.5 text-slate-500">{exec.trigger}</td>
                    <td className="px-4 py-3.5 text-slate-500 tabular-nums">{fmt(exec.duration_ms)}</td>
                    <td className="px-4 py-3.5 text-slate-400">
                      {new Date(exec.created_at).toLocaleString()}
                    </td>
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
