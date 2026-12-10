import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ChevronDown, ChevronRight, RotateCw, Square } from "lucide-react";
import { errorMessage, executionsApi } from "../api/client";
import { usePolling } from "../hooks";
import { isActive, type Execution, type StepResult } from "../types";
import StatusBadge from "../components/StatusBadge";

function fmt(ms: number | undefined | null) {
  if (ms == null) return null;
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(2)}s`;
}

function StepRow({ step, index }: { step: StepResult; index: number }) {
  const [open, setOpen] = useState(false);
  const duration = fmt(step.duration_ms);

  return (
    <div>
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center gap-3 px-5 py-3.5 hover:bg-slate-50 text-left transition-colors"
      >
        <span className="text-xs font-bold text-slate-300 w-5 text-center">{index + 1}</span>
        {open ? (
          <ChevronDown className="w-4 h-4 text-slate-400 flex-shrink-0" />
        ) : (
          <ChevronRight className="w-4 h-4 text-slate-400 flex-shrink-0" />
        )}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-slate-900">{step.step_name}</p>
          <p className="text-xs text-slate-400">{step.step_type}</p>
        </div>
        {(step.attempts ?? 1) > 1 && <span className="text-xs text-amber-600">{step.attempts} attempts</span>}
        {duration && <span className="text-xs text-slate-400 tabular-nums">{duration}</span>}
        <StatusBadge status={step.status} size="sm" />
      </button>

      {open && (
        <div className="px-5 pb-4 space-y-3">
          {step.error && (
            <div className="p-3 bg-red-50 border border-red-100 rounded-lg text-sm text-red-700">
              {step.error}
            </div>
          )}
          {step.output && (
            <pre className="bg-slate-900 text-slate-100 p-4 rounded-lg text-xs overflow-auto max-h-64 font-mono leading-relaxed">
              {JSON.stringify(step.output, null, 2)}
            </pre>
          )}
          {!step.error && !step.output && (
            <p className="text-sm text-slate-400 italic">No output</p>
          )}
        </div>
      )}
    </div>
  );
}

export default function ExecutionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [execution, setExecution] = useState<Execution | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionError, setActionError] = useState("");
  const navigate = useNavigate();

  const load = () => { if (id) executionsApi.get(id).then(setExecution).catch(() => {}).finally(() => setLoading(false)); };
  useEffect(load, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  usePolling(load, 1500, !!execution && isActive(execution.status));

  async function cancel() {
    try { setExecution(await executionsApi.cancel(execution!.id)); } catch (e) { setActionError(errorMessage(e)); }
  }
  async function retry() {
    try { navigate(`/executions/${(await executionsApi.retry(execution!.id)).id}`); } catch (e) { setActionError(errorMessage(e)); }
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>;
  }
  if (!execution) {
    return <div className="text-center py-20 text-slate-400">Execution not found</div>;
  }

  const duration = fmt(execution.duration_ms);

  return (
    <div className="max-w-3xl space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link to="/executions" className="p-2 hover:bg-slate-100 rounded-lg transition-colors">
          <ArrowLeft className="w-5 h-5 text-slate-500" />
        </Link>
        <div>
          <h1 className="text-xl font-bold text-slate-900">{execution.workflow_name}</h1>
          <p className="text-xs text-slate-400 font-mono mt-0.5">{execution.id}</p>
        </div>
        <div className="ml-auto flex gap-2">
          {isActive(execution.status) ? (
            <button onClick={cancel} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border border-slate-200 rounded-lg hover:bg-slate-50">
              <Square className="w-3.5 h-3.5" /> Cancel
            </button>
          ) : (
            <button onClick={retry} className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border border-slate-200 rounded-lg hover:bg-slate-50">
              <RotateCw className="w-3.5 h-3.5" /> Run again
            </button>
          )}
        </div>
      </div>
      {actionError && <p className="text-sm text-red-600">{actionError}</p>}

      {/* Meta */}
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-5">
          <div>
            <p className="text-xs text-slate-400 mb-1">Status</p>
            <StatusBadge status={execution.status} />
          </div>
          <div>
            <p className="text-xs text-slate-400 mb-1">Trigger</p>
            <p className="text-sm font-medium text-slate-900">{execution.trigger}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 mb-1">Duration</p>
            <p className="text-sm font-medium text-slate-900">{duration ?? "—"}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 mb-1">Started</p>
            <p className="text-sm font-medium text-slate-900">
              {execution.started_at ? new Date(execution.started_at).toLocaleString() : "—"}
            </p>
          </div>
        </div>

        {execution.error && (
          <div className="mt-4 p-3 bg-red-50 border border-red-100 rounded-lg text-sm text-red-700">
            <strong>Error:</strong> {execution.error}
          </div>
        )}
      </div>

      {/* Step results */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100">
          <h2 className="font-semibold text-slate-900">
            Step Results{" "}
            <span className="text-slate-400 font-normal text-sm">
              ({execution.step_results.length})
            </span>
          </h2>
        </div>

        {execution.step_results.length === 0 ? (
          <p className="p-10 text-center text-slate-400 text-sm">No step results recorded</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {execution.step_results.map((step, i) => (
              <StepRow key={step.step_id || i} step={step} index={i} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
