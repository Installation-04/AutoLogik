import { useEffect, useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, Info, Search, Sparkles } from "lucide-react";
import { api } from "../api";
import type { Analysis, Finding, Program } from "../types";
import Markdown from "../components/Markdown";
import { Spinner, useToast } from "../components/ui";

const FOCUS = [
  { id: "general", label: "Revue générale" },
  { id: "explain", label: "Expliquer le programme" },
  { id: "safety", label: "Sécurité / robustesse" },
  { id: "optimize", label: "Structure / optimisation" },
] as const;
const ICON = { error: <AlertCircle size={14} className="text-err" />, warning: <AlertTriangle size={14} className="text-warn" />, info: <Info size={14} className="text-muted" /> };

export default function AnalysisTab({ program }: { program: Program }) {
  const toast = useToast();
  const [data, setData] = useState<Analysis | null>(null);
  const [review, setReview] = useState<string | null>(null);
  const [focus, setFocus] = useState<(typeof FOCUS)[number]["id"]>("general");
  const [busy, setBusy] = useState(false);
  const [q, setQ] = useState("");
  const [only, setOnly] = useState<"all" | "orphans">("all");
  const [lvl, setLvl] = useState<"all" | Finding["level"]>("all");

  useEffect(() => {
    const t = setTimeout(() => {
      api.post<Analysis>(`/api/programs/${program.id}/analyze`, { content: program.content }).then(setData).catch((e) => toast("err", e instanceof Error ? e.message : String(e)));
    }, 400);
    return () => clearTimeout(t);
  }, [program.id, program.content]); // eslint-disable-line react-hooks/exhaustive-deps

  async function runReview() {
    setBusy(true);
    try {
      const r = await api.post<Analysis>(`/api/programs/${program.id}/analyze`, { content: program.content, spec: program.spec, ai: true, focus });
      setData(r); setReview(r.review);
    } catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  const rows = useMemo(() => (data?.xref ?? []).filter((x) => (!q || x.name.toLowerCase().includes(q.toLowerCase()) || x.description.toLowerCase().includes(q.toLowerCase()))
    && (only === "all" || (x.reads === 0 || x.writes === 0))), [data, q, only]);
  const findings = (data?.findings ?? []).filter((f) => lvl === "all" || f.level === lvl);

  if (!data) return <div className="flex items-center gap-2 p-8 text-sm text-muted"><Spinner /> Analyse…</div>;
  if (!program.content.routines.length && !program.content.aois.length) return <p className="p-8 text-sm text-muted">Rien à analyser pour l'instant : importe un L5X ou crée une routine.</p>;
  const s = data.stats;
  const count = (l: Finding["level"]) => data.findings.filter((f) => f.level === l).length;

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[["Tags", s.tags], ["Routines", s.routines], ["AOI / FB", s.aois], ["Échelons / lignes / réseaux", s.size], ["Constats", data.findings.length]].map(([k, v]) => (
          <div key={k as string} className="card px-4 py-3"><div className="text-xl font-semibold tabular-nums">{v}</div><div className="text-xs text-muted">{k}</div></div>
        ))}
      </section>
      {Object.keys(s.instructions).length > 0 && (
        <p className="text-xs text-muted">Instructions les plus utilisées : {Object.entries(s.instructions).filter(([, n]) => n > 0).map(([k, n]) => `${k} ×${n}`).join(" · ")}</p>
      )}

      <section>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <h3 className="text-[13px] font-semibold">Constats de l'analyse statique</h3>
          {(["all", "error", "warning", "info"] as const).map((l) => (
            <button key={l} onClick={() => setLvl(l)} className={`rounded-full border px-2.5 py-0.5 text-xs ${lvl === l ? "border-brand bg-brand/15 text-brand" : "border-line text-muted hover:text-ink"}`}>
              {l === "all" ? "Tous" : l === "error" ? `Erreurs ${count("error")}` : l === "warning" ? `Avertissements ${count("warning")}` : `Infos ${count("info")}`}
            </button>
          ))}
        </div>
        {findings.length === 0 ? <p className="card px-4 py-3 text-sm text-muted">Aucun constat à ce niveau.</p> : (
          <ul className="card divide-y divide-line">
            {findings.map((f, i) => (
              <li key={i} className="flex items-start gap-2.5 px-4 py-2 text-[13px]">
                <span className="mt-0.5">{ICON[f.level]}</span>
                <span><span className="font-medium">{f.where}</span> — {f.message}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-1.5 text-[11.5px] text-muted">Analyse heuristique du texte neutre (pas un compilateur) : « jamais écrit » peut être normal pour une entrée physique ou un tag écrit par la HMI. Vérifie dans l'IDE du fabricant.</p>
      </section>

      <section>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <h3 className="text-[13px] font-semibold">Références croisées des tags</h3>
          <div className="relative ml-auto"><Search size={13} className="pointer-events-none absolute left-2.5 top-2 text-muted" /><input className="input !w-52 !pl-8" placeholder="Filtrer…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <label className="flex items-center gap-1.5 text-xs text-muted"><input type="checkbox" checked={only === "orphans"} onChange={(e) => setOnly(e.target.checked ? "orphans" : "all")} /> Seulement lus-sans-écriture / écrits-sans-lecture / inutilisés</label>
        </div>
        <div className="card max-h-[420px] overflow-auto">
          <table className="w-full text-left text-[12.5px]">
            <thead className="sticky top-0 bg-panel text-xs text-muted"><tr><th className="px-3 py-2">Tag</th><th className="px-3 py-2">Type</th><th className="px-3 py-2 text-right">Lectures</th><th className="px-3 py-2 text-right">Écritures</th><th className="px-3 py-2">Écrit par</th><th className="px-3 py-2">Lu dans</th></tr></thead>
            <tbody className="divide-y divide-line">
              {rows.map((x) => (
                <tr key={x.name} className={x.reads === 0 && x.writes === 0 ? "text-muted" : ""}>
                  <td className="px-3 py-1.5 font-mono">{x.name}{x.address && <span className="ml-1.5 text-[11px] text-muted">{x.address}</span>}</td>
                  <td className="px-3 py-1.5 font-mono text-xs">{x.data_type}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{x.reads}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{x.writes}</td>
                  <td className="max-w-[220px] truncate px-3 py-1.5 text-xs" title={x.write_in.join("\n")}>{x.write_in.join(", ")}</td>
                  <td className="max-w-[220px] truncate px-3 py-1.5 text-xs" title={x.read_in.join("\n")}>{x.read_in.join(", ")}</td>
                </tr>
              ))}
              {rows.length === 0 && <tr><td colSpan={6} className="px-3 py-4 text-center text-muted">Aucun tag.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h3 className="mb-2 text-[13px] font-semibold">Revue par IA</h3>
        <div className="flex flex-wrap items-center gap-2">
          <select className="input !w-auto" value={focus} onChange={(e) => setFocus(e.target.value as typeof focus)} disabled={busy}>
            {FOCUS.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
          </select>
          <button className="btn btn-primary" onClick={runReview} disabled={busy}>{busy ? <Spinner /> : <Sparkles size={14} />} Analyser avec l'IA</button>
          <span className="text-xs text-muted">Le programme et le cahier des charges sont envoyés au fournisseur d'IA configuré (rien ne sort avec un modèle local).</span>
        </div>
        {busy && <p className="mt-3 text-[13px] text-muted">L'IA lit le programme… (un modèle local peut prendre plusieurs minutes)</p>}
        {review && !busy && <div className="card mt-3 p-5"><Markdown text={review} /><p className="mt-3 border-t border-line pt-2 text-[11.5px] text-muted">Revue automatique : peut contenir des erreurs. À valider par une personne qualifiée ; elle ne remplace pas une validation de sécurité fonctionnelle.</p></div>}
      </section>
    </div>
  );
}
