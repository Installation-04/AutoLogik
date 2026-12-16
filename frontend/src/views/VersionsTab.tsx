import { useCallback, useEffect, useState } from "react";
import { GitCompare, History, RotateCcw, Save, Trash2 } from "lucide-react";
import { api } from "../api";
import type { Content, Program, ProgramDiff, RoutineDiff, Version } from "../types";
import { Spinner, useConfirm, useToast } from "../components/ui";

const fmt = (iso: string) => new Date(iso).toLocaleString("fr-CA", { dateStyle: "medium", timeStyle: "short" });
const STATUS = { added: "ajoutée", removed: "supprimée", changed: "modifiée" } as const;

function DiffLines({ text }: { text: string }) {
  return (
    <pre className="max-h-72 overflow-auto rounded-lg border border-line bg-bg p-2 font-mono text-[12px] leading-snug">
      {text.split("\n").filter((l) => !l.startsWith("---") && !l.startsWith("+++")).map((l, i) => (
        <div key={i} className={l.startsWith("+") ? "bg-ok/10 text-ok" : l.startsWith("-") ? "bg-err/10 text-err" : l.startsWith("@@") ? "text-muted" : ""}>{l || " "}</div>
      ))}
    </pre>
  );
}

function RoutineBlock({ r }: { r: RoutineDiff }) {
  return (
    <div className="space-y-1">
      <div className="text-[13px]"><span className="font-mono font-medium">{r.name}</span> <span className="text-muted">({r.language}) — {STATUS[r.status]}{r.fields?.length ? `, ${r.fields.join(", ")}` : ""}</span></div>
      {r.diff && <DiffLines text={r.diff} />}
    </div>
  );
}

export default function VersionsTab({ program, onRestored }: { program: Program; onRestored: (c: Content) => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const [list, setList] = useState<Version[] | null>(null);
  const [label, setLabel] = useState("");
  const [open, setOpen] = useState<{ id: string; diff: ProgramDiff } | null>(null);
  const [busy, setBusy] = useState(false);
  const err = (e: unknown) => toast("err", e instanceof Error ? e.message : String(e));

  const load = useCallback(() => api.get<Version[]>(`/api/programs/${program.id}/versions`).then(setList).catch(err), [program.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { void load(); }, [load]);

  async function save() {
    setBusy(true);
    try { await api.post(`/api/programs/${program.id}/versions`, { label: label.trim() || "Version", content: program.content }); setLabel(""); await load(); toast("ok", "Version enregistrée."); }
    catch (e) { err(e); } finally { setBusy(false); }
  }
  async function compare(v: Version) {
    if (open?.id === v.id) return setOpen(null);
    try {
      setOpen({ id: v.id, diff: await api.get<ProgramDiff>(`/api/versions/${v.id}/diff`) });
    } catch (e) { err(e); }
  }
  async function restore(v: Version) {
    if (!(await confirm({ title: "Restaurer cette version ?", message: `« ${v.label} » (${fmt(v.created_at)}) remplacera le programme actuel. L'état actuel est gardé automatiquement dans l'historique.`, confirmLabel: "Restaurer" }))) return;
    try { const r = await api.post<{ content: Content }>(`/api/versions/${v.id}/restore`); onRestored(r.content); await load(); setOpen(null); toast("ok", "Version restaurée."); }
    catch (e) { err(e); }
  }
  async function remove(v: Version) {
    if (!(await confirm({ title: "Supprimer cette version ?", message: `« ${v.label} » sera retirée de l'historique.`, danger: true, confirmLabel: "Supprimer" }))) return;
    try { await api.del(`/api/versions/${v.id}`); setOpen((o) => (o?.id === v.id ? null : o)); await load(); } catch (e) { err(e); }
  }

  const d = open?.diff;
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-6">
      <div className="card flex flex-wrap items-end gap-2 p-4">
        <div className="min-w-[220px] flex-1"><label className="label">Enregistrer l'état actuel comme version</label>
          <input className="input" value={label} onChange={(e) => setLabel(e.target.value)} onKeyDown={(e) => e.key === "Enter" && save()} placeholder="Ex. : Avant essai en atelier, Version client rév. A…" /></div>
        <button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? <Spinner /> : <Save size={14} />} Enregistrer</button>
        <p className="w-full text-xs text-muted">Des instantanés automatiques sont aussi pris avant d'appliquer une proposition de l'IA, un renommage global ou une restauration (30 derniers gardés). L'historique est inclus dans les sauvegardes.</p>
      </div>

      {!list ? <div className="flex items-center gap-2 text-sm text-muted"><Spinner /> Chargement…</div> : list.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted"><History className="mx-auto mb-2" size={22} />Aucune version pour l'instant.</p>
      ) : (
        <ul className="space-y-2">
          {list.map((v) => (
            <li key={v.id} className="card p-3">
              <div className="flex flex-wrap items-center gap-2">
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[13.5px] font-medium">{v.label}{v.auto && <span className="ml-2 rounded-full bg-raised px-2 py-0.5 text-[11px] font-normal text-muted">auto</span>}</div>
                  <div className="text-xs text-muted">{fmt(v.created_at)} · {v.tags} tags · {v.routines} routine{v.routines > 1 ? "s" : ""}{v.aois ? ` · ${v.aois} AOI` : ""}</div>
                </div>
                <button className="btn !py-1" onClick={() => compare(v)}><GitCompare size={13} /> {open?.id === v.id ? "Masquer" : "Comparer à l'actuel"}</button>
                <button className="btn !py-1" onClick={() => restore(v)}><RotateCcw size={13} /> Restaurer</button>
                <button className="icon-btn hover:!text-err" onClick={() => remove(v)} aria-label="Supprimer la version"><Trash2 size={14} /></button>
              </div>
              {open?.id === v.id && d && (
                <div className="mt-3 space-y-3 border-t border-line pt-3">
                  {d.identical ? <p className="text-sm text-muted">Identique à l'état enregistré du programme.</p> : (
                    <>
                      <p className="text-xs text-muted">Du passé (« − ») vers l'actuel (« + »).</p>
                      {(d.tags.added.length > 0 || d.tags.removed.length > 0 || d.tags.changed.length > 0) && (
                        <div className="text-[13px]">
                          <div className="font-medium">Tags</div>
                          {d.tags.added.length > 0 && <div className="text-ok">+ {d.tags.added.join(", ")}</div>}
                          {d.tags.removed.length > 0 && <div className="text-err">− {d.tags.removed.join(", ")}</div>}
                          {d.tags.changed.map((t) => <div key={t.name} className="text-muted"><span className="font-mono text-ink">{t.name}</span> : {t.changes.map((c) => `${c.field} « ${String(c.before ?? "")} » → « ${String(c.after ?? "")} »`).join(" ; ")}</div>)}
                        </div>
                      )}
                      {d.routines.map((r) => <RoutineBlock key={r.name} r={r} />)}
                      {d.aois.map((a) => (
                        <div key={a.name} className="space-y-1">
                          <div className="text-[13px]"><span className="font-medium">AOI {a.name}</span> <span className="text-muted">— {STATUS[a.status]}{a.parameters_changed ? ", paramètres modifiés" : ""}{a.locals_changed ? ", variables locales modifiées" : ""}</span></div>
                          {a.routines?.map((r) => <RoutineBlock key={r.name} r={r} />)}
                        </div>
                      ))}
                    </>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
