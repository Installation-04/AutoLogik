import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Zap, Play, CheckCircle, TrendingUp, Plus, ArrowRight } from "lucide-react";
import { workflowsApi, executionsApi } from "../api/client";
import type { Workflow, Execution } from "../types";
import StatusBadge from "../components/StatusBadge";

function fmt(ms: number | undefined) {
  if (ms == null) return null;
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export default function Dashboard() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([workflowsApi.list(), executionsApi.list(20)])
      .then(([wfs, execs]) => {
        setWorkflows(wfs);
        setExecutions(execs);
      })
      .finally(() => setLoading(false));
  }, []);

  const activeCount = workflows.filter((w) => w.is_active).length;
  const successCount = executions.filter((e) => e.status === "success").length;
  const successRate =
    executions.length > 0 ? Math.round((successCount / executions.length) * 100) : 0;

  const stats = [
    { label: "Total Workflows", value: workflows.length, icon: Zap, color: "text-blue-600", bg: "bg-blue-50" },
    { label: "Active", value: activeCount, icon: Play, color: "text-green-600", bg: "bg-green-50" },
    { label: "Executions", value: executions.length, icon: CheckCircle, color: "text-purple-600", bg: "bg-purple-50" },
    { label: "Success Rate", value: `${successRate}%`, icon: TrendingUp, color: "text-emerald-600", bg: "bg-emerald-50" },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-400 text-sm">
        Loading…
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-slate-500 text-sm mt-0.5">Overview of your automation workflows</p>
        </div>
        <Link
          to="/workflows/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
        >
          <Plus className="w-4 h-4" /> New Workflow
        </Link>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map(({ label, value, icon: Icon, color, bg }) => (
          <div key={label} className="bg-white rounded-xl p-5 border border-slate-200">
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-500">{label}</p>
              <div className={`w-8 h-8 ${bg} rounded-lg flex items-center justify-center`}>
                <Icon className={`w-4 h-4 ${color}`} />
              </div>
            </div>
            <p className="text-3xl font-bold text-slate-900 mt-2">{value}</p>
          </div>
        ))}
      </div>

      {/* Recent executions */}
      <div className="bg-white rounded-xl border border-slate-200">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <h2 className="font-semibold text-slate-900">Recent Executions</h2>
          <Link
            to="/executions"
            className="flex items-center gap-1 text-sm text-blue-600 hover:text-blue-700"
          >
            View all <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {executions.length === 0 ? (
          <div className="px-5 py-12 text-center">
            <Play className="w-8 h-8 mx-auto text-slate-300 mb-2" />
            <p className="text-slate-400 text-sm">No executions yet — run a workflow to get started.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {executions.slice(0, 8).map((exec) => (
              <Link
                key={exec.id}
                to={`/executions/${exec.id}`}
                className="flex items-center justify-between px-5 py-3.5 hover:bg-slate-50 transition-colors"
              >
                <div>
                  <p className="text-sm font-medium text-slate-900">
                    {exec.workflow_name || "Unknown Workflow"}
                  </p>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {new Date(exec.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  {exec.duration_ms != null && (
                    <span className="text-xs text-slate-400">{fmt(exec.duration_ms)}</span>
                  )}
                  <StatusBadge status={exec.status} size="sm" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Workflows quick view */}
      {workflows.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200">
          <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
            <h2 className="font-semibold text-slate-900">Workflows</h2>
            <Link
              to="/workflows"
              className="flex items-center gap-1 text-sm text-blue-600 hover:text-blue-700"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {workflows.slice(0, 5).map((wf) => (
              <div key={wf.id} className="flex items-center justify-between px-5 py-3.5">
                <div>
                  <p className="text-sm font-medium text-slate-900">{wf.name}</p>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {wf.steps.length} step{wf.steps.length !== 1 ? "s" : ""} · {wf.trigger_type} ·{" "}
                    {wf.execution_count} run{wf.execution_count !== 1 ? "s" : ""}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  {wf.last_execution_status && (
                    <StatusBadge status={wf.last_execution_status} size="sm" />
                  )}
                  <span
                    className={`text-xs font-medium ${
                      wf.is_active ? "text-green-600" : "text-slate-400"
                    }`}
                  >
                    {wf.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
