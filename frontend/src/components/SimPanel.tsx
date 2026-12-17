import { useCallback, useEffect, useRef, useState } from "react";
import { Pin, Play, Pause, RotateCcw, StepForward } from "lucide-react";
import { api } from "../api";
import type { AOI, LadderRung, Routine, Tag } from "../types";
import Ladder from "./Ladder";
import ScenarioPanel from "./ScenarioPanel";

interface WatchRow {
  name: string; type: string; description: string; forced: boolean;
  value?: number | boolean; members?: Record<string, number | boolean>; forced_members?: string[]; aoi?: string;
}
interface SimOut { state: Record<string, unknown>; trace: Record<string, LadderRung[]>; watch: WatchRow[]; warnings: string[] }
type Val = boolean | number;

export default function SimPanel({ tags, routines, aois, routine }: { tags: Tag[]; routines: Routine[]; aois: AOI[]; routine: string }) {
  const [out, setOut] = useState<SimOut | null>(null);
  const [running, setRunning] = useState(false);
  const [forced, setForced] = useState<Record<string, Val>>({});
  const [error, setError] = useState("");
  const [scans, setScans] = useState(0);
  const [speed, setSpeed] = useState(100);
  const [mode, setMode] = useState<"live" | "scenario">("live");
  const stateRef = useRef<Record<string, unknown> | null>(null);
  const busy = useRef(false);
  const pending = useRef<Record<string, Val>>({});
  const content = { tags, routines, aois };
  const contentKey = JSON.stringify(content);
  const forcedRef = useRef(forced); forcedRef.current = forced;
  const contentRef = useRef(content); contentRef.current = content;

  const step = useCallback(async (n = 1, reset = false) => {
    if (busy.current) return;
    busy.current = true;
    try {
      const set = pending.current; pending.current = {};
      const r = await api.post<SimOut>("/api/simulate", { content: contentRef.current, state: reset ? null : stateRef.current, forced: forcedRef.current, dt_ms: speed, scans: n, set });
      stateRef.current = r.state; setOut(r); setError("");
      setScans(Number(r.state.__scan ?? 0));
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); setRunning(false); }
    finally { busy.current = false; }
  }, [speed]);

  // un changement de programme repart d'un état neuf
  useEffect(() => { stateRef.current = null; const t = window.setTimeout(() => step(0, true), 200); return () => window.clearTimeout(t); }, [contentKey]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => step(1), 100);
    return () => window.clearInterval(id);
  }, [running, step]);

  const toggle = (name: string, cur: Val) => { pending.current[name.toLowerCase()] = !cur; if (!running) step(1); };
  const setNum = (name: string, v: string) => { const n = Number(v); if (!Number.isNaN(n)) { pending.current[name.toLowerCase()] = n; if (!running) step(1); } };
  const force = (name: string, cur: Val) => setForced((f) => { const k = name.toLowerCase(); const c = { ...f }; if (k in c) delete c[k]; else c[k] = cur; return c; });
  const reset = () => { setRunning(false); setForced({}); forcedRef.current = {}; step(0, true); };

  const rungs = out?.trace[routine];
  const cell = (name: string, v: Val | undefined, isBool: boolean) => {
    const k = name.toLowerCase();
    const isForced = k in forced;
    return (
      <div className="flex items-center gap-1.5">
        {isBool ? (
          <button onClick={() => toggle(name, Boolean(v))} className={`h-5 w-9 rounded-full border text-[10px] font-bold ${v ? "border-ok bg-ok/25 text-ok" : "border-line bg-raised text-muted"}`}>{v ? "1" : "0"}</button>
        ) : (
          <input className="input !w-20 !py-0.5 text-right font-mono text-xs" defaultValue={String(v ?? 0)} key={String(v)} onBlur={(e) => setNum(name, e.target.value)} onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()} />
        )}
        <button title={isForced ? "Retirer le forçage" : "Forcer cette valeur (le programme ne peut plus la changer)"} onClick={() => force(name, v ?? 0)} className={`icon-btn !p-1 ${isForced ? "!text-warn" : ""}`}><Pin size={12} /></button>
      </div>
    );
  };

  return (
    <div className="flex h-full flex-col">
      <div className="flex gap-1 border-b border-line bg-panel px-3 pt-2 text-xs">
        {(["live", "scenario"] as const).map((m) => (
          <button key={m} onClick={() => { setMode(m); setRunning(false); }} className={`rounded-t-md px-3 py-1.5 ${mode === m ? "bg-bg font-medium text-ink" : "text-muted hover:text-ink"}`}>{m === "live" ? "Interactif" : "Scénario de test"}</button>
        ))}
      </div>
      {mode === "scenario" ? <ScenarioPanel tags={tags} routines={routines} aois={aois} /> : (<>
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-panel px-4 py-2 text-xs">
        <button className={`btn !py-1 ${running ? "" : "btn-primary"}`} onClick={() => setRunning((x) => !x)}>{running ? <><Pause size={13} /> Pause</> : <><Play size={13} /> Exécuter</>}</button>
        <button className="btn !py-1" onClick={() => { setRunning(false); step(1); }} title="Un balayage"><StepForward size={13} /> Pas</button>
        <button className="btn !py-1" onClick={reset}><RotateCcw size={13} /> Réinitialiser</button>
        <label className="ml-2 flex items-center gap-1 text-muted">Temps / balayage
          <select className="input !w-24 !py-0.5" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
            {[10, 50, 100, 250, 500, 1000].map((v) => <option key={v} value={v}>{v} ms</option>)}
          </select></label>
        <span className="ml-auto font-mono text-muted">balayage {scans}</span>
      </div>
      {error && <p className="border-b border-line bg-err/10 px-4 py-1.5 text-xs text-err">{error}</p>}
      {out?.warnings.map((w, i) => <p key={i} className="border-b border-line bg-warn/10 px-4 py-1 text-xs text-muted">⚠ {w}</p>)}
      <div className="grid min-h-0 flex-1 lg:grid-cols-[3fr_minmax(240px,2fr)]">
        <div className="min-h-0 overflow-auto">{rungs ? <Ladder rungs={rungs} /> : <p className="p-6 text-center text-sm text-muted">{"Routine "}{routines.find((r) => r.name === routine)?.language === "ST" ? "en texte structuré : elle est simulée, suis les valeurs des tags à droite." : "FBD : elle n'est pas simulée."}</p>}</div>
        <div className="min-h-0 overflow-auto border-l border-line">
          <table className="w-full text-[12px]">
            <tbody>
              {out?.watch.map((w) => (
                <tr key={w.name} className="border-b border-line/60 align-top">
                  <td className="px-3 py-1.5"><div className="font-mono">{w.name}</div><div className="text-[10px] text-muted">{w.type}</div></td>
                  <td className="px-2 py-1.5">
                    {w.members ? (
                      <div className="space-y-1">
                        {Object.entries(w.members).map(([m, v]) => (
                          <div key={m} className="flex items-center justify-between gap-2"><span className="font-mono text-muted">.{m}</span>{cell(`${w.name}.${m}`, v, typeof v === "boolean")}</div>
                        ))}
                        {"acc" in w.members && "pre" in w.members && Number(w.members.pre) > 0 && (
                          <div className="h-1.5 overflow-hidden rounded bg-raised"><div className="h-full bg-brand" style={{ width: `${Math.min(100, (Number(w.members.acc) / Number(w.members.pre)) * 100)}%` }} /></div>
                        )}
                      </div>
                    ) : cell(w.name, w.value, typeof w.value === "boolean" || /^BOOL/i.test(w.type))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      </>)}
    </div>
  );
}
