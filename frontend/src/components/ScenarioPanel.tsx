import { useEffect, useState } from "react";
import { CheckCircle2, ListChecks, Play, XCircle } from "lucide-react";
import { api } from "../api";
import type { AOI, Routine, Tag } from "../types";

interface Result { line: number; text: string; ok: boolean; info: string; t: number }
interface Out { results: Result[]; duration_ms: number; signals: Record<string, [number, boolean][]>; passed: number; failed: number; warnings: string[] }

const EXAMPLE = `# Un scénario = des actions (set, force, unforce, reset), des attentes (wait en ms) et des vérifications (expect).
# Exemple : adapte les noms à tes tags.
# set PB_Stop 1
# set PB_Start 1
# wait 100
# set PB_Start 0
# expect Run_Req 1
# wait 3500
# expect Motor_Run 1
`;

function Chrono({ out }: { out: Out }) {
  const names = Object.keys(out.signals);
  const W = 560, L = 130, RH = 26, T = Math.max(out.duration_ms, 1);
  const x = (t: number) => L + (t / T) * (W - L - 10);
  return (
    <svg viewBox={`0 0 ${W} ${names.length * RH + 24}`} width="100%" role="img" aria-label="Chronogramme">
      {names.map((n, i) => {
        const y0 = 8 + i * RH + RH - 6, y1 = 8 + i * RH + 4;
        const pts = out.signals[n];
        let d = "";
        pts.forEach(([t, v], k) => {
          const yy = v ? y1 : y0;
          d += k === 0 ? `M ${x(t)} ${yy}` : ` L ${x(t)} ${pts[k - 1][1] ? y1 : y0} L ${x(t)} ${yy}`;
        });
        d += ` L ${x(T)} ${pts[pts.length - 1][1] ? y1 : y0}`;
        return (
          <g key={n}>
            <text x={L - 8} y={(y0 + y1) / 2 + 4} textAnchor="end" className="fill-muted" fontSize={11} fontFamily="ui-monospace,monospace">{n}</text>
            <path d={d} fill="none" stroke="rgb(var(--c-brand))" strokeWidth={1.6} />
          </g>
        );
      })}
      <text x={L} y={names.length * RH + 20} fontSize={10} className="fill-muted">0 ms</text>
      <text x={W - 10} y={names.length * RH + 20} fontSize={10} textAnchor="end" className="fill-muted">{out.duration_ms} ms</text>
    </svg>
  );
}

export default function ScenarioPanel({ tags, routines, aois }: { tags: Tag[]; routines: Routine[]; aois: AOI[] }) {
  const key = "autologik.scenario." + tags.map((t) => t.name).join(",").slice(0, 200);
  const [script, setScript] = useState(() => sessionStorage.getItem(key) ?? EXAMPLE);
  const [out, setOut] = useState<Out | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { sessionStorage.setItem(key, script); }, [key, script]);

  async function run() {
    setBusy(true); setErr("");
    try { setOut(await api.post<Out>("/api/simulate/scenario", { content: { tags, routines, aois }, script })); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }
  return (
    <div className="grid h-full min-h-0 gap-3 p-3 lg:grid-cols-[minmax(260px,2fr)_3fr]">
      <div className="flex min-h-0 flex-col gap-2">
        <textarea className="input min-h-[200px] flex-1 resize-none font-mono text-[12px]" spellCheck={false} value={script} onChange={(e) => setScript(e.target.value)} aria-label="Scénario de test" />
        <button className="btn btn-primary" onClick={run} disabled={busy}><Play size={13} /> Lancer le scénario</button>
        <p className="text-[11px] text-muted">Commandes : <code>set TAG 1</code>, <code>wait 3000</code>, <code>expect TAG 1</code> (ou <code>expect TAG &gt;= 5</code>), <code>force</code>, <code>unforce</code>, <code>reset</code>.</p>
      </div>
      <div className="min-h-0 space-y-3 overflow-auto">
        {err && <p className="text-xs text-err">{err}</p>}
        {!out && !err && <p className="mt-10 text-center text-sm text-muted"><ListChecks className="mx-auto mb-2" size={22} />Écris un scénario et lance-le : chaque « expect » est vérifié et un chronogramme est tracé.</p>}
        {out && (<>
          <p className={`text-sm font-medium ${out.failed ? "text-err" : "text-ok"}`}>{out.failed ? `${out.failed} échec${out.failed > 1 ? "s" : ""}` : "Tout passe"} · {out.passed} vérification{out.passed > 1 ? "s" : ""} réussie{out.passed > 1 ? "s" : ""} · {out.duration_ms} ms simulées</p>
          {out.warnings.map((w, i) => <p key={i} className="text-xs text-muted">⚠ {w}</p>)}
          <ul className="space-y-0.5 font-mono text-[12px]">
            {out.results.map((r) => (
              <li key={r.line} className="flex items-center gap-2">
                {r.ok ? <CheckCircle2 size={13} className="text-ok" /> : <XCircle size={13} className="text-err" />}
                <span className="text-muted">{r.t} ms</span><span>{r.text}</span>{r.info && <span className={r.ok ? "text-muted" : "text-err"}>— {r.info}</span>}
              </li>
            ))}
          </ul>
          {Object.keys(out.signals).length > 0 && <div className="rounded-lg border border-line bg-panel p-2"><Chrono out={out} /></div>}
        </>)}
      </div>
    </div>
  );
}
