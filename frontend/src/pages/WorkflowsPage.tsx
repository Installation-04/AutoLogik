import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Edit2, Trash2, Play, Power, Zap, Clock, Webhook } from "lucide-react";
import { workflowsApi } from "../api/client";
import type { Workflow } from "../types";
import StatusBadge from "../components/StatusBadge";

const TRIGGER_ICONS = {
  manual: Play,
  webhook: Webhook,
  schedule: Clock,
};

function fmt(ms: number | undefined) {
  if (ms == null) return null;
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    load();
  }, []);

  function load() {
    workflowsApi.list().then(setWorkflows).finally(() => setLoading(false));
  }

  async function handleToggle(id: string) {
    await workflowsApi.toggle(id);
    setWorkflows((prev) => prev.map((w) => (w.id === id ? { ...w, is_active: !w.is_active } : w)));
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this workflow and all its execution history?")) return;
    await workflowsApi.delete(id);
    setWorkflows((prev) => prev.filter((w) => w.id !== id));
  }

  async function handleRun(id: string) {
    setRunningId(id);
    setError(null);
    try {
      await workflowsApi.run(id);
      load();
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Run failed";
      setError(msg);
    } finally {
      setRunningId(null);
    }
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>;
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Workflows</h1>
          <p className="text-slate-500 text-sm mt-0.5">
            {workflows.length} workflow{workflows.length !== 1 ? "s" : ""}
          </p>
        </div>
        <Link
          to="/workflows/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
        >
          <Plus className="w-4 h-4" /> New Workflow
        </Link>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-3 rounded-lg">
          {error}
        </div>
      )}

      {workflows.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-16 text-center">
          <Zap className="w-10 h-10 mx-auto text-slate-300 mb-3" />
          <h3 className="font-medium text-slate-900 mb-1">No workflows yet</h3>
          <p className="text-slate-400 text-sm mb-5">Create your first automation workflow to get started</p>
          <Link
            to="/workflows/new"
            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700"
          >
            <Plus className="w-4 h-4" /> Create Workflow
          </Link>
        </div>
      ) : (
        <div className="grid gap-3">
          {workflows.map((wf) => {
            const TriggerIcon = TRIGGER_ICONS[wf.trigger_type] ?? Play;
            return (
              <div key={wf.id} className="bg-white rounded-xl border border-slate-200 p-5">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-semibold text-slate-900">{wf.name}</h3>
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                          wf.is_active
                            ? "bg-green-50 text-green-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {wf.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    {wf.description && (
                      <p className="text-sm text-slate-500 mt-1">{wf.description}</p>
                    )}
                    <div className="flex items-center gap-4 mt-3 text-xs text-slate-400 flex-wrap">
                      <span className="flex items-center gap-1">
                        <TriggerIcon className="w-3.5 h-3.5" />
                        {wf.trigger_type}
                      </span>
                      <span>{wf.steps.length} step{wf.steps.length !== 1 ? "s" : ""}</span>
                      <span>{wf.execution_count} run{wf.execution_count !== 1 ? "s" : ""}</span>
                      {wf.last_execution_status && (
                        <StatusBadge status={wf.last_execution_status} size="sm" />
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5 flex-shrink-0">
                    <button
                      onClick={() => handleRun(wf.id)}
                      disabled={!wf.is_active || runningId === wf.id}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                    >
                      <Play className="w-3.5 h-3.5" />
                      {runningId === wf.id ? "Running…" : "Run"}
                    </button>
                    <Link
                      to={`/workflows/${wf.id}/edit`}
                      className="p-2 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition-colors"
                    >
                      <Edit2 className="w-4 h-4" />
                    </Link>
                    <button
                      onClick={() => handleToggle(wf.id)}
                      className={`p-2 rounded-lg transition-colors ${
                        wf.is_active
                          ? "text-green-600 hover:bg-green-50"
                          : "text-slate-400 hover:bg-slate-100"
                      }`}
                      title={wf.is_active ? "Deactivate" : "Activate"}
                    >
                      <Power className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(wf.id)}
                      className="p-2 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
