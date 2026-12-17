import { useState } from "react";
import { api } from "../api";
import type { Folder, ProgramMeta, Vendor } from "../types";
import { VENDOR_LONG, VERSION_HINTS } from "../types";
import { Modal, VendorDot, useToast } from "../components/ui";

export default function NewProgramModal({ folders, folderId, onClose, onCreated }: { folders: Folder[]; folderId: string | null; onClose: () => void; onCreated: (id: string) => void }) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [vendor, setVendor] = useState<Vendor>("rockwell");
  const [model, setModel] = useState("");
  const [version, setVersion] = useState("");
  const [folder, setFolder] = useState<string>(folderId ?? "");
  const path = (f: Folder): string => { const p = folders.find((x) => x.id === f.parent_id); return p ? `${path(p)} / ${f.name}` : f.name; };

  async function create() {
    if (!name.trim()) return;
    try { const p = await api.post<ProgramMeta>("/api/programs", { name: name.trim(), vendor, plc_model: model, plc_version: version, folder_id: folder || null }); onCreated(p.id); }
    catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
  }
  return (
    <Modal title="Nouveau programme" onClose={onClose} footer={<><button className="btn" onClick={onClose}>Annuler</button><button className="btn btn-primary" disabled={!name.trim()} onClick={create}>Créer</button></>}>
      <div className="space-y-4">
        <div><label className="label">Nom</label><input autoFocus className="input" value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && create()} placeholder="Convoyeur_C3" /></div>
        <div>
          <label className="label">Fabricant</label>
          <div className="grid gap-2">
            {(Object.keys(VENDOR_LONG) as Vendor[]).map((v) => (
              <button key={v} onClick={() => setVendor(v)} className={`card flex items-center gap-3 px-3.5 py-2.5 text-left text-[13px] ${vendor === v ? "!border-brand bg-brand/10" : "hover:border-muted"}`}><VendorDot vendor={v} /> {VENDOR_LONG[v]}</button>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Modèle d'automate</label><input className="input" list="np-model" value={model} onChange={(e) => setModel(e.target.value)} placeholder="ex. 1756-L83E" />
            <datalist id="np-model">{VERSION_HINTS[vendor].model.map((m) => <option key={m} value={m} />)}</datalist></div>
          <div><label className="label">{VERSION_HINTS[vendor].versionLabel}</label><input className="input" list="np-version" value={version} onChange={(e) => setVersion(e.target.value)} placeholder="ex. v32.00" />
            <datalist id="np-version">{VERSION_HINTS[vendor].version.map((m) => <option key={m} value={m} />)}</datalist></div>
          <p className="col-span-2 -mt-1 text-xs text-muted">Le format des fichiers (L5X, SCL, XML) change selon la version : indique celle du logiciel qui importera le fichier. Modifiable plus tard.</p>
        </div>
        <div>
          <label className="label">Dossier</label>
          <select className="input" value={folder} onChange={(e) => setFolder(e.target.value)}>
            <option value="">(racine)</option>
            {[...folders].sort((a, b) => path(a).localeCompare(path(b))).map((f) => <option key={f.id} value={f.id}>{path(f)}</option>)}
          </select>
        </div>
      </div>
    </Modal>
  );
}
