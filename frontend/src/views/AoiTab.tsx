import { useState } from "react";
import { Box, Download, Plus, Sparkles, Trash2 } from "lucide-react";
import { download } from "../api";
import type { AOI, Content, Param, Program, Tag } from "../types";
import { useConfirm, useToast } from "../components/ui";
import RoutinesEditor from "./RoutinesEditor";

const NAMES = { rockwell: ["AOI", "Add-On Instruction"], siemens: ["bloc fonctionnel", "FB (FUNCTION_BLOCK)"], schneider: ["bloc fonctionnel", "FB (POU functionBlock)"] };
const TYPES = ["BOOL", "SINT", "INT", "DINT", "REAL", "TIME", "STRING", "TIMER", "COUNTER", "TON", "TOF", "CTU", "CTD"];

export default function AoiTab({ program, onChange, onAsk }: { program: Program; onChange: (c: Content) => void; onAsk: (target?: string) => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const aois = program.content.aois;
  const [idx, setIdx] = useState(0);
  const a: AOI | undefined = aois[Math.min(idx, aois.length - 1)];
  const [kind, long] = NAMES[program.vendor];
  const set = (list: AOI[]) => onChange({ ...program.content, aois: list });
  const patch = (p: Partial<AOI>) => set(aois.map((x, k) => (k === idx ? { ...x, ...p } : x)));

  function add() {
    let n = aois.length + 1;
    while (aois.some((x) => x.name === `Instr_${n}`)) n++;
    set([...aois, {
      name: `Instr_${n}`, description: "", revision: "1.0",
      parameters: [{ name: "Cmd", data_type: "BOOL", usage: "input", description: "", required: true, visible: true, default: null },
                   { name: "Out", data_type: "BOOL", usage: "output", description: "", required: true, visible: true, default: null }],
      locals: [], routines: [{ name: "Logic", language: "RLL", description: "", code: "XIC(Cmd)OTE(Out);", is_main: true }],
    }]);
    setIdx(aois.length);
  }
  async function remove() {
    if (!a || !(await confirm({ title: `Supprimer ${kind === "AOI" ? "l'AOI" : "le bloc"} ?`, message: `« ${a.name} » sera retiré. Les tags qui l'utilisent comme type ne seront pas modifiés.`, danger: true, confirmLabel: "Supprimer" }))) return;
    set(aois.filter((_, k) => k !== idx));
    setIdx(0);
  }
  async function exportAoi() {
    if (!a) return;
    try { toast("ok", `Fichier enregistré : ${await download(`/api/programs/${program.id}/export/aoi-l5x?aoi=${encodeURIComponent(a.name)}`, `${a.name}.L5X`)}`); }
    catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
  }
  const setParam = (i: number, p: Partial<Param>) => patch({ parameters: a!.parameters.map((x, k) => (k === i ? { ...x, ...p } : x)) });
  const setLocal = (i: number, p: Partial<Tag>) => patch({ locals: a!.locals.map((x, k) => (k === i ? { ...x, ...p } : x)) });
  const cell = "w-full bg-transparent px-2 py-1.5 outline-none focus:bg-brand/5";

  return (
    <div className="flex h-full min-h-0">
      <aside className="w-56 shrink-0 space-y-1 overflow-auto border-r border-line bg-panel p-3">
        <button className="btn btn-primary w-full" onClick={add}><Plus size={14} /> Nouveau {kind}</button>
        <button className="btn w-full" onClick={() => onAsk("")}><Sparkles size={14} /> Générer par IA</button>
        {aois.map((x, i) => (
          <button key={i} onClick={() => setIdx(i)} className={`flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-[13px] ${i === idx ? "bg-brand/15" : "text-muted hover:bg-raised hover:text-ink"}`}>
            <Box size={14} className="shrink-0 text-brand" /><span className="truncate">{x.name}</span>
          </button>
        ))}
        {!aois.length && <p className="px-1 pt-3 text-xs leading-relaxed text-muted">Crée tes propres instructions réutilisables ({long}). Une fois créées, utilise le nom comme type d'un tag (l'instance) et appelle-la depuis tes routines.</p>}
      </aside>
      {!a ? (
        <div className="flex flex-1 items-center justify-center text-[13px] text-muted">Aucun {kind} dans ce programme.</div>
      ) : (
        <div className="min-w-0 flex-1 overflow-auto">
          <div className="space-y-5 p-5">
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[200px] flex-1"><label className="label">Nom</label><input className="input font-mono" value={a.name} onChange={(e) => patch({ name: e.target.value })} /></div>
              <div className="w-24"><label className="label">Révision</label><input className="input font-mono" value={a.revision} onChange={(e) => patch({ revision: e.target.value })} /></div>
              <div className="min-w-[240px] flex-[2]"><label className="label">Description</label><input className="input" value={a.description} onChange={(e) => patch({ description: e.target.value })} /></div>
              <button className="btn" onClick={() => onAsk(a.name)} title="L'IA réécrit cette instruction"><Sparkles size={14} /> Réécrire par IA</button>
              {program.vendor === "rockwell" && <button className="btn" onClick={exportAoi}><Download size={14} /> Exporter l'AOI (.L5X)</button>}
              <button className="icon-btn hover:!text-err" onClick={remove} aria-label="Supprimer"><Trash2 size={16} /></button>
            </div>

            <section>
              <div className="mb-2 flex items-center justify-between"><h3 className="text-[13px] font-semibold">Paramètres</h3>
                <button className="btn-ghost btn !py-1" onClick={() => patch({ parameters: [...a.parameters, { name: `Param_${a.parameters.length + 1}`, data_type: "BOOL", usage: "input", description: "", required: true, visible: true, default: null }] })}><Plus size={13} /> Paramètre</button></div>
              <div className="card overflow-x-auto"><table className="w-full min-w-[640px] text-[13px]">
                <thead><tr className="border-b border-line text-left text-xs text-muted"><th className="px-2 py-2 font-medium">Nom</th><th className="px-2 font-medium">Type</th><th className="px-2 font-medium">Sens</th><th className="px-2 font-medium">Description</th><th className="w-9" /></tr></thead>
                <tbody>
                  {a.parameters.map((p, i) => (
                    <tr key={i} className="border-b border-line/60 last:border-0">
                      <td className="w-44"><input className={`${cell} font-mono`} value={p.name} onChange={(e) => setParam(i, { name: e.target.value })} aria-label="Nom du paramètre" /></td>
                      <td className="w-32"><input className={`${cell} font-mono`} list="aoi-types" value={p.data_type} onChange={(e) => setParam(i, { data_type: e.target.value })} aria-label="Type du paramètre" /></td>
                      <td className="w-32"><select className={`${cell} cursor-pointer`} value={p.usage} onChange={(e) => setParam(i, { usage: e.target.value as Param["usage"] })}>
                        <option value="input" className="bg-panel">entrée</option><option value="output" className="bg-panel">sortie</option><option value="inout" className="bg-panel">entrée/sortie</option></select></td>
                      <td><input className={cell} value={p.description} onChange={(e) => setParam(i, { description: e.target.value })} /></td>
                      <td><button className="icon-btn hover:!text-err" onClick={() => patch({ parameters: a.parameters.filter((_, k) => k !== i) })} aria-label="Supprimer le paramètre"><Trash2 size={14} /></button></td>
                    </tr>
                  ))}
                  {!a.parameters.length && <tr><td colSpan={5} className="py-6 text-center text-muted">Aucun paramètre.</td></tr>}
                </tbody></table></div>
            </section>

            <section>
              <div className="mb-2 flex items-center justify-between"><h3 className="text-[13px] font-semibold">Variables locales <span className="font-normal text-muted">(conservées entre les appels)</span></h3>
                <button className="btn-ghost btn !py-1" onClick={() => patch({ locals: [...a.locals, { name: `Local_${a.locals.length + 1}`, data_type: "BOOL", description: "", initial: null, direction: "local", address: "" }] })}><Plus size={13} /> Variable</button></div>
              {a.locals.length > 0 && <div className="card overflow-x-auto"><table className="w-full min-w-[560px] text-[13px]"><tbody>
                {a.locals.map((t, i) => (
                  <tr key={i} className="border-b border-line/60 last:border-0">
                    <td className="w-44"><input className={`${cell} font-mono`} value={t.name} onChange={(e) => setLocal(i, { name: e.target.value })} aria-label="Nom" /></td>
                    <td className="w-32"><input className={`${cell} font-mono`} list="aoi-types" value={t.data_type} onChange={(e) => setLocal(i, { data_type: e.target.value })} aria-label="Type" /></td>
                    <td><input className={cell} value={t.description} onChange={(e) => setLocal(i, { description: e.target.value })} aria-label="Description" /></td>
                    <td className="w-9"><button className="icon-btn hover:!text-err" onClick={() => patch({ locals: a.locals.filter((_, k) => k !== i) })} aria-label="Supprimer"><Trash2 size={14} /></button></td>
                  </tr>))}
              </tbody></table></div>}
            </section>
            <datalist id="aoi-types">{[...TYPES, ...aois.map((x) => x.name)].map((t) => <option key={t} value={t} />)}</datalist>

            <section>
              <h3 className="mb-2 text-[13px] font-semibold">Logique</h3>
              <div className="h-[520px] overflow-hidden rounded-xl border border-line">
                <RoutinesEditor key={a.name + idx} vendor={program.vendor} routines={a.routines} aois={aois} defaultMain="Logic" emptyTitle="Cette instruction n'a pas encore de logique"
                  onChange={(routines) => patch({ routines })} />
              </div>
              <p className="mt-2 text-xs text-muted">Utilise directement les noms des paramètres et des variables locales. Appel : <span className="font-mono">{a.name}(Instance{a.parameters.slice(0, 3).map((p) => `, ${p.name}`).join("")})</span> en ladder, <span className="font-mono">Inst: {a.name}({a.parameters.find((p) => p.usage === "input")?.name ?? "Param"} := …)</span> en FBD.</p>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
