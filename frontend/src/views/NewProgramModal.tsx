import { useState } from "react";
import { api } from "../api";
import type { Folder, ProgramMeta, Vendor } from "../types";
import { VENDOR_LONG } from "../types";
import { Modal, VendorDot, useToast } from "../components/ui";

export default function NewProgramModal({ folders, folderId, onClose, onCreated }: { folders: Folder[]; folderId: string | null; onClose: () => void; onCreated: (id: string) => void }) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [vendor, setVendor] = useState<Vendor>("rockwell");
  const [folder, setFolder] = useState<string>(folderId ?? "");
  const path = (f: Folder): string => { const p = folders.find((x) => x.id === f.parent_id); return p ? `${path(p)} / ${f.name}` : f.name; };

  async function create() {
    if (!name.trim()) return;
    try { const p = await api.post<ProgramMeta>("/api/programs", { name: name.trim(), vendor, folder_id: folder || null }); onCreated(p.id); }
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
