import { useCallback, useEffect, useRef, useState } from "react";
import { BookMarked, Check, Trash2, Upload } from "lucide-react";
import { api } from "../api";
import type { FormatRef, Program } from "../types";
import { Modal, useConfirm, useToast } from "../components/ui";

const ACCEPT: Record<string, string> = { rockwell: ".L5X,.l5x,.xml", siemens: ".scl,.xml,.txt", schneider: ".xml,.st,.txt" };
const HOWTO: Record<string, string> = {
  rockwell: "Dans Studio 5000 : crée un petit programme (un tag, un échelon), clic droit sur le programme → Export Program… (.L5X), avec la version que tu vises.",
  siemens: "Dans TIA Portal : génère une source SCL depuis un petit bloc (clic droit → Générer une source à partir des blocs), ou exporte-le en XML (Openness/SimaticML).",
  schneider: "Dans Machine Expert : Projet → Exporter PLCopenXML… depuis un petit projet (une variable, un POU).",
};

export default function ReferencesModal({ program, onClose, onSelect }: { program: Program; onClose: () => void; onSelect: (id: string) => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const input = useRef<HTMLInputElement>(null);
  const [refs, setRefs] = useState<FormatRef[]>([]);
  const [open, setOpen] = useState<FormatRef | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get<FormatRef[]>(`/api/references?vendor=${program.vendor}`).then(setRefs).catch(() => {}), [program.vendor]);
  useEffect(() => { void load(); }, [load]);

  async function upload(f: File) {
    setBusy(true); setError("");
    try {
      const r = await api.upload<FormatRef>(`/api/references?vendor=${program.vendor}`, f);
      await load(); setOpen(await api.get<FormatRef>(`/api/references/${r.id}`));
      toast("ok", "Référence analysée. Choisis-la pour ce programme pour l'utiliser.");
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); if (input.current) input.current.value = ""; }
  }
  async function del(r: FormatRef) {
    if (!(await confirm({ title: "Supprimer la référence ?", message: `« ${r.name} » sera retirée (les programmes qui l'utilisent n'en auront plus).`, danger: true, confirmLabel: "Supprimer" }))) return;
    await api.del(`/api/references/${r.id}`); if (open?.id === r.id) setOpen(null); if (program.format_ref === r.id) onSelect(""); await load();
  }
  const show = (r: FormatRef) => api.get<FormatRef>(`/api/references/${r.id}`).then(setOpen);

  return (
    <Modal title={<span className="flex items-center gap-2"><BookMarked size={16} className="text-brand" /> Références de format</span>} onClose={onClose} width="max-w-3xl">
      <p className="text-[13px] leading-relaxed text-muted">
        La structure exacte du fichier change selon la version du logiciel. Importe ici un <b className="text-ink">export réel</b> de ta version : l'application en lit la révision, le schéma et les options,
        les reprend dans ses exports, te montre les écarts avec ce qu'elle génère, et les donne en contexte à l'IA. {HOWTO[program.vendor]}
      </p>
      <div className="mt-3 flex items-center gap-2">
        <input ref={input} type="file" accept={ACCEPT[program.vendor]} hidden onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        <button className="btn btn-primary" disabled={busy} onClick={() => input.current?.click()}><Upload size={14} /> {busy ? "Analyse…" : "Importer un fichier de référence"}</button>
        {program.format_ref && <button className="btn" onClick={() => onSelect("")}>Ne plus utiliser de référence</button>}
      </div>
      {error && <p className="mt-3 rounded-lg border border-err/40 bg-err/10 px-3 py-2 text-[13px] text-err">{error}</p>}
      <div className="mt-4 grid gap-3 md:grid-cols-[1fr_1.4fr]">
        <ul className="space-y-1.5">
          {refs.length === 0 && <li className="text-[13px] text-muted">Aucune référence pour ce fabricant pour l'instant.</li>}
          {refs.map((r) => (
            <li key={r.id} className={`card flex items-center gap-2 p-2.5 ${open?.id === r.id ? "border-brand/60" : ""}`}>
              <button className="min-w-0 flex-1 text-left" onClick={() => show(r)}>
                <p className="truncate text-[13px] font-medium">{r.name}</p>
                <p className="text-[11px] text-muted">{r.kind.toUpperCase()}{r.software_revision ? ` · rév. ${r.software_revision}` : ""} · {r.elements} éléments</p>
              </button>
              {program.format_ref === r.id
                ? <span className="flex items-center gap-1 text-xs text-ok"><Check size={13} /> Utilisée</span>
                : <button className="btn !py-1 text-xs" onClick={() => onSelect(r.id)}>Utiliser</button>}
              <button className="icon-btn hover:!text-err" aria-label="Supprimer" onClick={() => del(r)}><Trash2 size={14} /></button>
            </li>
          ))}
        </ul>
        <div className="min-h-[120px] rounded-xl border border-line bg-bg p-3 text-[12px]">
          {!open ? <p className="text-muted">Sélectionne une référence pour voir ce qui en a été extrait.</p> : (
            <div className="space-y-2">
              <p className="font-medium">{open.name}</p>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 font-mono">
                {Object.entries(open.meta ?? {}).filter(([, v]) => typeof v === "string").map(([k, v]) => (<><dt className="text-muted">{k}</dt><dd className="truncate" title={String(v)}>{String(v)}</dd></>))}
              </dl>
              {open.samples && Object.entries(open.samples).slice(0, 6).map(([k, v]) => (
                <details key={k}><summary className="cursor-pointer text-muted">Exemple &lt;{k}&gt;</summary><pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-all rounded bg-panel p-2 font-mono text-[11px]">{v}</pre></details>
              ))}
            </div>
          )}
        </div>
      </div>
      <p className="mt-3 text-[11.5px] text-muted">Le fichier de référence n'est pas conservé : seule son analyse (en-tête, structure, extraits) est enregistrée localement. N'importe pas de fichier contenant de la propriété intellectuelle que tu ne veux pas stocker.</p>
    </Modal>
  );
}
