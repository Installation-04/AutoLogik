import { useMemo, useRef, useState } from "react";
import { Download, FileUp, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { api, download } from "../api";
import type { Content, Direction, IoImport, Program, Tag } from "../types";
import { Modal, Spinner, useToast } from "../components/ui";

const TYPES: Record<string, string[]> = {
  rockwell: ["BOOL", "SINT", "INT", "DINT", "LINT", "REAL", "STRING", "TIMER", "COUNTER", "CONTROL"],
  siemens: ["Bool", "Int", "DInt", "Real", "Time", "String", "TON", "TOF", "TP", "CTU", "CTD"],
  schneider: ["BOOL", "INT", "UINT", "DINT", "REAL", "TIME", "STRING", "TON", "TOF", "TP", "CTU", "CTD", "R_TRIG", "F_TRIG"],
};

export default function TagsTab({ program, onChange, onSnapshot }: { program: Program; onChange: (c: Content) => void; onSnapshot: (label: string) => unknown }) {
  const toast = useToast();
  const file = useRef<HTMLInputElement>(null);
  const [imp, setImp] = useState<IoImport | null>(null);
  const [impBusy, setImpBusy] = useState(false);
  const [update, setUpdate] = useState(false);
  const [ren, setRen] = useState<{ old: string; name: string } | null>(null);
  const err = (e: unknown) => toast("err", e instanceof Error ? e.message : String(e));

  async function readIo(f: File) {
    setImpBusy(true);
    try { setImp(await api.upload<IoImport>("/api/tags/import", f)); } catch (e) { err(e); }
    finally { setImpBusy(false); if (file.current) file.current.value = ""; }
  }
  function applyIo() {
    if (!imp) return;
    const idx = new Map(program.content.tags.map((t, i) => [t.name.toLowerCase(), i]));
    const next = [...program.content.tags];
    let added = 0, updated = 0;
    for (const t of imp.tags) {
      const i = idx.get(t.name.toLowerCase());
      if (i === undefined) { next.push(t); added++; }
      else if (update) { next[i] = { ...next[i], ...t, name: next[i].name }; updated++; }
    }
    onChange({ ...program.content, tags: next });
    setImp(null);
    toast("ok", `${added} tag(s) ajouté(s)${updated ? `, ${updated} mis à jour` : ""}${imp.tags.length - added - updated ? `, ${imp.tags.length - added - updated} déjà présent(s) ignoré(s)` : ""}.`);
  }
  async function rename() {
    if (!ren) return;
    try {
      await onSnapshot("Avant renommage global");
      const r = await api.post<{ content: Content; occurrences: number; routines: Record<string, number> }>("/api/refactor/rename-tag", { content: program.content, old: ren.old, new: ren.name });
      onChange(r.content);
      setRen(null);
      toast("ok", `« ${ren.old} » → « ${ren.name} » : ${r.occurrences} occurrence(s) dans le code${Object.keys(r.routines).length ? ` (${Object.keys(r.routines).join(", ")})` : ""}.`);
    } catch (e) { err(e); }
  }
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
          <input ref={file} type="file" hidden accept=".csv,.tsv,.txt,.xlsx" onChange={(e) => e.target.files?.[0] && readIo(e.target.files[0])} />
          <button className="btn" onClick={() => file.current?.click()} disabled={impBusy} title="CSV ou Excel : Nom, Adresse, Type, Description, E/S (DI/DO/AI/AO)">{impBusy ? <Spinner /> : <FileUp size={14} />} Importer une liste d'E/S</button>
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
                <td className="whitespace-nowrap"><button className="icon-btn" onClick={() => setRen({ old: t.name, name: t.name })} aria-label="Renommer partout" title="Renommer partout (liste + code)"><Pencil size={13} /></button><button className="icon-btn hover:!text-err" onClick={() => onChange({ ...program.content, tags: tags.filter((_, k) => k !== i) })} aria-label="Supprimer le tag"><Trash2 size={14} /></button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={7} className="py-12 text-center text-muted">{tags.length ? "Aucun tag ne correspond au filtre." : "Aucun tag. Ajoute-en un, ou laisse l'assistant les déclarer."}</td></tr>}
          </tbody>
        </table>
        <datalist id={`types-${program.vendor}`}>{[...TYPES[program.vendor], ...program.content.aois.map((a) => a.name)].map((t) => <option key={t} value={t} />)}</datalist>
      </div>
      {imp && (
        <Modal title={`Liste d'E/S : ${imp.tags.length} tag(s) détecté(s)`} width="max-w-3xl" onClose={() => setImp(null)}
          footer={<><button className="btn" onClick={() => setImp(null)}>Annuler</button><button className="btn btn-primary" disabled={!imp.tags.length} onClick={applyIo}>Ajouter au programme</button></>}>
          <div className="space-y-3 text-[13px]">
            {imp.warnings.length > 0 && <ul className="list-disc space-y-0.5 rounded-lg border border-warn/40 bg-warn/5 py-2 pl-7 pr-3 text-xs">{imp.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>}
            <div className="max-h-72 overflow-auto rounded-lg border border-line"><table className="w-full text-left text-xs"><thead className="sticky top-0 bg-panel text-muted"><tr><th className="px-2 py-1.5">Nom</th><th className="px-2">Type</th><th className="px-2">Sens</th><th className="px-2">Adresse</th><th className="px-2">Description</th></tr></thead>
              <tbody className="divide-y divide-line">{imp.tags.map((t) => <tr key={t.name}><td className="px-2 py-1 font-mono">{t.name}</td><td className="px-2 font-mono">{t.data_type}</td><td className="px-2">{t.direction}</td><td className="px-2 font-mono">{t.address}</td><td className="px-2 text-muted">{t.description}</td></tr>)}</tbody></table></div>
            <label className="flex items-center gap-2 text-xs text-muted"><input type="checkbox" checked={update} onChange={(e) => setUpdate(e.target.checked)} /> Mettre à jour les tags qui existent déjà (sinon ils sont ignorés)</label>
          </div>
        </Modal>
      )}
      {ren && (
        <Modal title={`Renommer « ${ren.old} » partout`} onClose={() => setRen(null)}
          footer={<><button className="btn" onClick={() => setRen(null)}>Annuler</button><button className="btn btn-primary" disabled={!ren.name.trim() || ren.name === ren.old} onClick={rename}>Renommer</button></>}>
          <label className="label">Nouveau nom</label>
          <input autoFocus className="input font-mono" value={ren.name} onChange={(e) => setRen({ ...ren, name: e.target.value })} onKeyDown={(e) => e.key === "Enter" && ren.name !== ren.old && rename()} />
          <p className="mt-2 text-xs text-muted">Remplace le nom dans la liste de tags et dans le code ladder, FBD et ST du programme (pas à l'intérieur des AOI). Un instantané automatique est pris avant, tu peux le restaurer dans l'onglet Versions.</p>
        </Modal>
      )}
      <p className="mt-2 text-xs text-muted">Tape un nom pour modifier. Pour un TIMER, « Valeur init. » = préréglage en millisecondes. Les tableaux s'écrivent <code className="font-mono">DINT[10]</code>.</p>
    </div>
  );
}
