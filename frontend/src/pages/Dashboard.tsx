import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Zap, Play, CheckCircle, TrendingUp, Plus, ArrowRight } from "lucide-react";
import { workflowsApi, executionsApi, statsApi } from "../api/client";
import { fmtDuration, usePolling } from "../hooks";
import type { Workflow, Execution, Stats } from "../types";
import StatusBadge from "../components/StatusBadge";

const fmt = (ms: number | undefined) => fmtDuration(ms);

function DailyChart({ daily }: { daily: Stats["daily"] }) {
  const max = Math.max(1, ...daily.map((d) => d.success + d.failed + d.other));
  return (
    <div className="flex gap-2 h-36" role="img" aria-label="Executions per day">
      {daily.map((d) => {
        const total = d.success + d.failed + d.other;
        const h = (n: number) => `${(n / max) * 100}%`;
        return (
          <div key={d.date} className="flex-1 flex flex-col items-center gap-1 min-w-0" title={`${d.date}: ${d.success} ok, ${d.failed} failed, ${d.other} other`}>
            <div className="w-full flex-1 flex flex-col-reverse rounded overflow-hidden bg-slate-50">
              <div className="bg-green-500" style={{ height: h(d.success) }} />
              <div className="bg-red-500" style={{ height: h(d.failed) }} />
              <div className="bg-slate-300" style={{ height: h(d.other) }} />
            </div>
            <span className="text-[10px] text-slate-400">{total ? total : ""}</span>
            <span className="text-[10px] text-slate-400">{d.date.slice(5)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function Dashboard() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [summary, setSummary] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () =>
    Promise.all([workflowsApi.list(), executionsApi.list({ limit: 20 }), statsApi.get(7)])
      .then(([wfs, execs, st]) => {
        setWorkflows(wfs);
        setExecutions(execs);
        setSummary(st);
      })
      .finally(() => setLoading(false));

  useEffect(() => { load(); }, []);
  usePolling(load, 5000, (summary?.executions_running ?? 0) > 0);

  const stats = [
    { label: "Workflows", value: summary?.workflows_total ?? 0, icon: Zap, color: "text-blue-600", bg: "bg-blue-50" },
    { label: "Active", value: summary?.workflows_active ?? 0, icon: Play, color: "text-green-600", bg: "bg-green-50" },
    { label: "Runs (7 days)", value: summary?.executions_total ?? 0, icon: CheckCircle, color: "text-purple-600", bg: "bg-purple-50" },
    { label: "Success Rate", value: summary?.success_rate == null ? "—" : `${summary.success_rate}%`, icon: TrendingUp, color: "text-emerald-600", bg: "bg-emerald-50" },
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

      {summary && (
        <div className="grid lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold text-slate-900">Executions per day</h2>
              <span className="text-xs text-slate-400">
                avg {fmtDuration(summary.avg_duration_ms ?? undefined) ?? "—"}
                {summary.executions_running > 0 && ` · ${summary.executions_running} running`}
              </span>
            </div>
            <DailyChart daily={summary.daily} />
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-5">
            <h2 className="font-semibold text-slate-900 mb-3">Top failing</h2>
            {summary.top_failing.length === 0 ? (
              <p className="text-sm text-slate-400">No failures this week 🎉</p>
            ) : (
              <ul className="space-y-2">
                {summary.top_failing.map((f) => (
                  <li key={f.workflow_id} className="flex items-center justify-between text-sm">
                    <Link to={`/workflows/${f.workflow_id}/edit`} className="text-slate-700 hover:text-blue-600 truncate">{f.name}</Link>
                    <span className="text-red-600 font-medium tabular-nums">{f.failures}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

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
