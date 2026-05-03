import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Plus, Trash2, ChevronUp, ChevronDown, Save, ArrowLeft } from "lucide-react";
import { workflowsApi } from "../api/client";
import type { Step } from "../types";

const STEP_TYPES = [
  { value: "http_request", label: "HTTP Request" },
  { value: "log", label: "Log Message" },
  { value: "condition", label: "Condition" },
  { value: "notification", label: "Notification" },
  { value: "transform", label: "Transform" },
  { value: "wait", label: "Wait" },
];

const TRIGGER_TYPES = [
  { value: "manual", label: "Manual", desc: "Trigger via API or dashboard" },
  { value: "webhook", label: "Webhook", desc: "Trigger via incoming HTTP request" },
  { value: "schedule", label: "Schedule", desc: "Trigger on a cron schedule" },
];

function defaultConfig(type: string): Record<string, unknown> {
  switch (type) {
    case "http_request": return { url: "", method: "GET", headers: {}, body: null, timeout: 30 };
    case "log": return { message: "", level: "info" };
    case "condition": return { expression: "", on_false: "stop" };
    case "notification": return { title: "", message: "", channel: "default" };
    case "transform": return { operations: [] };
    case "wait": return { duration_ms: 1000 };
    default: return {};
  }
}

function StepConfig({
  type,
  config,
  onChange,
}: {
  type: string;
  config: Record<string, unknown>;
  onChange: (c: Record<string, unknown>) => void;
}) {
  const set = (key: string, value: unknown) => onChange({ ...config, [key]: value });

  switch (type) {
    case "http_request":
      return (
        <div className="space-y-3">
          <div className="flex gap-2">
            <select
              value={(config.method as string) || "GET"}
              onChange={(e) => set("method", e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white w-28 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {["GET", "POST", "PUT", "PATCH", "DELETE"].map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            <input
              value={(config.url as string) || ""}
              onChange={(e) => set("url", e.target.value)}
              placeholder="https://api.example.com/endpoint"
              className="flex-1 px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <textarea
            value={
              config.body
                ? typeof config.body === "string"
                  ? config.body
                  : JSON.stringify(config.body, null, 2)
                : ""
            }
            onChange={(e) => {
              try {
                set("body", JSON.parse(e.target.value));
              } catch {
                set("body", e.target.value);
              }
            }}
            placeholder='Request body (JSON), e.g. {"key": "value"}'
            rows={3}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-mono resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">Timeout:</label>
            <input
              type="number"
              value={(config.timeout as number) || 30}
              onChange={(e) => set("timeout", Number(e.target.value))}
              min={1}
              max={120}
              className="w-20 px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <span className="text-sm text-slate-400">seconds</span>
          </div>
        </div>
      );

    case "log":
      return (
        <div className="space-y-3">
          <textarea
            value={(config.message as string) || ""}
            onChange={(e) => set("message", e.target.value)}
            placeholder='Log message — supports {{template}} syntax, e.g. "Status: {{steps.step-1.status_code}}"'
            rows={2}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">Level:</label>
            <select
              value={(config.level as string) || "info"}
              onChange={(e) => set("level", e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="info">Info</option>
              <option value="warning">Warning</option>
              <option value="error">Error</option>
            </select>
          </div>
        </div>
      );

    case "condition":
      return (
        <div className="space-y-3">
          <input
            value={(config.expression as string) || ""}
            onChange={(e) => set("expression", e.target.value)}
            placeholder='Expression, e.g. {{steps.step-1.status_code}} == 200'
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-500">If false:</label>
            <select
              value={(config.on_false as string) || "stop"}
              onChange={(e) => set("on_false", e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="stop">Stop workflow</option>
              <option value="continue">Continue</option>
            </select>
          </div>
        </div>
      );

    case "notification":
      return (
        <div className="space-y-3">
          <input
            value={(config.title as string) || ""}
            onChange={(e) => set("title", e.target.value)}
            placeholder="Notification title"
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <textarea
            value={(config.message as string) || ""}
            onChange={(e) => set("message", e.target.value)}
            placeholder="Message body"
            rows={2}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <input
            value={(config.channel as string) || "default"}
            onChange={(e) => set("channel", e.target.value)}
            placeholder="Channel (e.g. default, slack, email)"
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
      );

    case "wait":
      return (
        <div className="flex items-center gap-2">
          <input
            type="number"
            value={(config.duration_ms as number) || 1000}
            onChange={(e) => set("duration_ms", Number(e.target.value))}
            min={100}
            max={30000}
            step={100}
            className="w-32 px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <span className="text-sm text-slate-400">milliseconds (max 30 000)</span>
        </div>
      );

    default:
      return <p className="text-sm text-slate-400 italic">No configuration needed</p>;
  }
}

export default function WorkflowBuilderPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [triggerType, setTriggerType] = useState<"manual" | "webhook" | "schedule">("manual");
  const [triggerConfig, setTriggerConfig] = useState<Record<string, unknown>>({});
  const [steps, setSteps] = useState<Step[]>([]);
  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [nameError, setNameError] = useState("");

  useEffect(() => {
    if (isEdit && id) {
      workflowsApi.get(id).then((wf) => {
        setName(wf.name);
        setDescription(wf.description || "");
        setTriggerType(wf.trigger_type);
        setTriggerConfig(wf.trigger_config);
        setSteps(wf.steps);
      }).finally(() => setLoading(false));
    }
  }, [id, isEdit]);

  function addStep() {
    const type = "log";
    setSteps((prev) => [
      ...prev,
      { id: `step-${Date.now()}`, name: "New Step", type, config: defaultConfig(type) },
    ]);
  }

  function updateStep(index: number, patch: Partial<Step>) {
    setSteps((prev) =>
      prev.map((s, i) => {
        if (i !== index) return s;
        const next = { ...s, ...patch };
        if (patch.type && patch.type !== s.type) next.config = defaultConfig(patch.type);
        return next;
      })
    );
  }

  function removeStep(index: number) {
    setSteps((prev) => prev.filter((_, i) => i !== index));
  }

  function moveStep(index: number, dir: -1 | 1) {
    setSteps((prev) => {
      const next = [...prev];
      const target = index + dir;
      if (target < 0 || target >= next.length) return prev;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }

  async function handleSave() {
    if (!name.trim()) {
      setNameError("Name is required");
      return;
    }
    setNameError("");
    setSaving(true);
    try {
      const data = { name, description, trigger_type: triggerType, trigger_config: triggerConfig, steps };
      if (isEdit && id) {
        await workflowsApi.update(id, data);
      } else {
        await workflowsApi.create(data);
      }
      navigate("/workflows");
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Save failed";
      alert(msg);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Loading…</div>;
  }

  return (
    <div className="max-w-2xl space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-slate-100 rounded-lg transition-colors"
        >
          <ArrowLeft className="w-5 h-5 text-slate-500" />
        </button>
        <h1 className="text-2xl font-bold text-slate-900">
          {isEdit ? "Edit Workflow" : "New Workflow"}
        </h1>
      </div>

      {/* Basic info */}
      <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <h2 className="font-semibold text-slate-800">Basic Info</h2>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Name <span className="text-red-500">*</span>
          </label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="My Automation"
            className={`w-full px-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${nameError ? "border-red-400" : "border-slate-200"}`}
          />
          {nameError && <p className="text-red-500 text-xs mt-1">{nameError}</p>}
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Description</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Optional description…"
            rows={2}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
      </section>

      {/* Trigger */}
      <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <h2 className="font-semibold text-slate-800">Trigger</h2>
        <div className="grid grid-cols-3 gap-3">
          {TRIGGER_TYPES.map((t) => (
            <button
              key={t.value}
              onClick={() => setTriggerType(t.value as "manual" | "webhook" | "schedule")}
              className={`p-3 rounded-lg border text-left transition-colors ${
                triggerType === t.value
                  ? "border-blue-400 bg-blue-50"
                  : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              <p className={`text-sm font-medium ${triggerType === t.value ? "text-blue-700" : "text-slate-900"}`}>
                {t.label}
              </p>
              <p className="text-xs text-slate-400 mt-0.5 leading-tight">{t.desc}</p>
            </button>
          ))}
        </div>

        {triggerType === "schedule" && (
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Cron Expression</label>
            <input
              value={(triggerConfig.cron as string) || ""}
              onChange={(e) => setTriggerConfig({ ...triggerConfig, cron: e.target.value })}
              placeholder="*/5 * * * *  (every 5 minutes)"
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        )}

        {triggerType === "webhook" && (
          <p className="text-sm text-slate-500 bg-slate-50 p-3 rounded-lg border border-slate-200">
            After saving, you can trigger this workflow via a POST request to{" "}
            <code className="font-mono text-blue-600">/api/workflows/&#123;id&#125;/run</code>.
          </p>
        )}
      </section>

      {/* Steps */}
      <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-800">Steps</h2>
          <button
            onClick={addStep}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> Add Step
          </button>
        </div>

        {steps.length === 0 ? (
          <div className="text-center py-8 border-2 border-dashed border-slate-200 rounded-lg">
            <p className="text-sm text-slate-400">
              No steps yet — add a step to define what this workflow does.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {steps.map((step, i) => (
              <div key={step.id} className="border border-slate-200 rounded-lg overflow-hidden">
                {/* Step header */}
                <div className="flex items-center gap-2 px-3 py-2.5 bg-slate-50 border-b border-slate-200">
                  <span className="text-xs font-bold text-slate-400 w-5 text-center">{i + 1}</span>
                  <input
                    value={step.name}
                    onChange={(e) => updateStep(i, { name: e.target.value })}
                    className="flex-1 text-sm font-medium bg-transparent outline-none text-slate-900 placeholder-slate-400 min-w-0"
                    placeholder="Step name"
                  />
                  <select
                    value={step.type}
                    onChange={(e) => updateStep(i, { type: e.target.value as Step["type"] })}
                    className="text-xs px-2 py-1 border border-slate-200 rounded bg-white focus:outline-none"
                  >
                    {STEP_TYPES.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                  <div className="flex items-center">
                    <button
                      onClick={() => moveStep(i, -1)}
                      disabled={i === 0}
                      className="p-1 text-slate-400 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      <ChevronUp className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => moveStep(i, 1)}
                      disabled={i === steps.length - 1}
                      className="p-1 text-slate-400 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      <ChevronDown className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => removeStep(i)}
                      className="p-1 text-slate-400 hover:text-red-500 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Step config */}
                <div className="p-4">
                  <StepConfig
                    type={step.type}
                    config={step.config}
                    onChange={(c) => updateStep(i, { config: c })}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Actions */}
      <div className="flex justify-end gap-3 pb-6">
        <button
          onClick={() => navigate(-1)}
          className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 transition-colors"
        >
          Cancel
        </button>
        <button
          onClick={handleSave}
          disabled={saving}
          className="inline-flex items-center gap-2 px-5 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          <Save className="w-4 h-4" />
          {saving ? "Saving…" : "Save Workflow"}
        </button>
      </div>
    </div>
  );
}
