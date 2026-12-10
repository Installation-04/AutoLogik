import { useEffect, useState } from "react";
import { KeyRound, Lock, Plus, Trash2 } from "lucide-react";
import { errorMessage, variablesApi } from "../api/client";
import type { Variable } from "../types";

export default function VariablesPage() {
  const [vars, setVars] = useState<Variable[]>([]);
  const [key, setKey] = useState("");
  const [value, setValue] = useState("");
  const [secret, setSecret] = useState(true);
  const [error, setError] = useState("");

  const load = () => variablesApi.list().then(setVars);
  useEffect(() => { load(); }, []);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await variablesApi.save(key.trim(), value, secret);
      setKey(""); setValue("");
      load();
    } catch (err) { setError(errorMessage(err)); }
  }

  async function remove(k: string) {
    if (!confirm(`Delete variable ${k}?`)) return;
    await variablesApi.delete(k);
    load();
  }

  const input = "px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500";

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Variables &amp; Secrets</h1>
        <p className="text-slate-500 text-sm mt-0.5">
          Use them in any step as <code className="font-mono text-blue-600">{"{{vars.NAME}}"}</code>. Secret values are never returned by the API and are masked in execution logs.
        </p>
      </div>

      <form onSubmit={add} className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap gap-3 items-center">
        <input value={key} onChange={(e) => setKey(e.target.value)} placeholder="NAME" required pattern="[A-Za-z_][A-Za-z0-9_]*" className={`${input} w-40 font-mono`} />
        <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="value" required type={secret ? "password" : "text"} className={`${input} flex-1 min-w-40`} autoComplete="off" />
        <label className="flex items-center gap-1.5 text-sm text-slate-600">
          <input type="checkbox" checked={secret} onChange={(e) => setSecret(e.target.checked)} /> Secret
        </label>
        <button className="inline-flex items-center gap-1.5 px-3 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700">
          <Plus className="w-4 h-4" /> Save
        </button>
        {error && <p className="w-full text-sm text-red-600">{error}</p>}
      </form>

      <div className="bg-white rounded-xl border border-slate-200 divide-y divide-slate-100">
        {vars.length === 0 ? (
          <div className="p-12 text-center">
            <KeyRound className="w-8 h-8 mx-auto text-slate-300 mb-2" />
            <p className="text-slate-400 text-sm">No variables yet</p>
          </div>
        ) : vars.map((v) => (
          <div key={v.key} className="flex items-center gap-3 px-5 py-3">
            {v.is_secret && <Lock className="w-3.5 h-3.5 text-amber-500" />}
            <span className="font-mono text-sm text-slate-900 w-48 truncate">{v.key}</span>
            <span className="flex-1 font-mono text-sm text-slate-500 truncate">{v.value}</span>
            <button onClick={() => remove(v.key)} className="p-1.5 text-slate-400 hover:text-red-600 rounded-lg hover:bg-red-50">
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
