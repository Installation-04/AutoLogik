import { useMemo, useState } from "react";
import { Download, Plus, Search, Trash2 } from "lucide-react";
import { download } from "../api";
import type { Content, Direction, Program, Tag } from "../types";
import { useToast } from "../components/ui";

const TYPES: Record<string, string[]> = {
  rockwell: ["BOOL", "SINT", "INT", "DINT", "LINT", "REAL", "STRING", "TIMER", "COUNTER", "CONTROL"],
  siemens: ["Bool", "Int", "DInt", "Real", "Time", "String", "TON", "TOF", "TP", "CTU", "CTD"],
  schneider: ["BOOL", "INT", "UINT", "DINT", "REAL", "TIME", "STRING", "TON", "TOF", "TP", "CTU", "CTD", "R_TRIG", "F_TRIG"],
};

export default function TagsTab({ program, onChange }: { program: Program; onChange: (c: Content) => void }) {
  const toast = useToast();
  const [q, setQ] = useState("");
  const { tags } = program.content;
  const rock = program.vendor === "rockwell";
  const rows = useMemo(() => tags.map((t, i) => ({ t, i })).filter(({ t }) => !q || `${t.name} ${t.description} ${t.address}`.toLowerCase().includes(q.toLowerCase())), [tags, q]);

  const set = (i: number, patch: Partial<Tag>) => onChange({ ...program.content, tags: tags.map((t, k) => (k === i ? { ...t, ...patch } : t)) });
  const add = () => {
    let n = tags.length + 1;
    while (tags.some((t) => t.name === `Tag_${n}`)) n++;
    onChange({ ...program.content, tags: [...tags, { name: `Tag_${n}`, data_type: TYPES[program.vendor][0], description: "", initial: null, direction: "local", address: "" }] });
  };
  const csv = async (target: string) => {
    try { toast("ok", `Téléchargé : ${await download(`/api/programs/${program.id}/export/${target}`, "tags.csv")}`); } catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
  };
  const cell = "w-full bg-transparent px-2 py-1.5 outline-none focus:bg-brand/5";

  return (
    <div className="p-5">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative w-64"><Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" /><input className="input !pl-8" placeholder="Filtrer les tags…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <span className="text-xs text-muted">{tags.length} tag{tags.length > 1 ? "s" : ""}</span>
        <div className="ml-auto flex gap-2">
          <button className="btn" onClick={() => csv("csv")}><Download size={14} /> CSV</button>
          {rock && <button className="btn" onClick={() => csv("rockwell-csv")}><Download size={14} /> CSV Studio 5000</button>}
          <button className="btn btn-primary" onClick={add}><Plus size={14} /> Tag</button>
        </div>
      </div>
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[760px] text-[13px]">
          <thead><tr className="border-b border-line text-left text-xs text-muted">
            <th className="px-2 py-2 font-medium">Nom</th><th className="px-2 font-medium">Type</th>
            {!rock && <th className="px-2 font-medium">Sens</th>}
            <th className="px-2 font-medium">{rock ? "Alias de (E/S)" : "Adresse"}</th><th className="px-2 font-medium">Valeur init.</th><th className="px-2 font-medium">Description</th><th className="w-9" />
          </tr></thead>
          <tbody>
            {rows.map(({ t, i }) => (
              <tr key={i} className="border-b border-line/60 last:border-0 hover:bg-raised/60">
                <td className="min-w-[150px]"><input className={`${cell} font-mono`} value={t.name} onChange={(e) => set(i, { name: e.target.value })} aria-label="Nom" /></td>
                <td className="w-36"><input className={`${cell} font-mono`} list={`types-${program.vendor}`} value={t.data_type} onChange={(e) => set(i, { data_type: e.target.value })} aria-label="Type" /></td>
                {!rock && <td className="w-28"><select className={`${cell} cursor-pointer`} value={t.direction} onChange={(e) => set(i, { direction: e.target.value as Direction })}><option value="local" className="bg-panel">local</option><option value="input" className="bg-panel">entrée</option><option value="output" className="bg-panel">sortie</option></select></td>}
                <td className="w-44"><input className={`${cell} font-mono`} value={t.address} placeholder={rock ? "Local:1:I.Data.0" : "%IX0.0"} onChange={(e) => set(i, { address: e.target.value })} aria-label="Adresse" /></td>
                <td className="w-28"><input className={`${cell} font-mono`} value={t.initial ?? ""} onChange={(e) => set(i, { initial: e.target.value || null })} aria-label="Valeur initiale" /></td>
                <td><input className={cell} value={t.description} onChange={(e) => set(i, { description: e.target.value })} aria-label="Description" /></td>
                <td><button className="icon-btn hover:!text-err" onClick={() => onChange({ ...program.content, tags: tags.filter((_, k) => k !== i) })} aria-label="Supprimer le tag"><Trash2 size={14} /></button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={7} className="py-12 text-center text-muted">{tags.length ? "Aucun tag ne correspond au filtre." : "Aucun tag. Ajoute-en un, ou laisse l'assistant les déclarer."}</td></tr>}
          </tbody>
        </table>
        <datalist id={`types-${program.vendor}`}>{[...TYPES[program.vendor], ...program.content.aois.map((a) => a.name)].map((t) => <option key={t} value={t} />)}</datalist>
      </div>
      <p className="mt-2 text-xs text-muted">Tape un nom pour modifier. Pour un TIMER, « Valeur init. » = préréglage en millisecondes. Les tableaux s'écrivent <code className="font-mono">DINT[10]</code>.</p>
    </div>
  );
}
