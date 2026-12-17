import { useCallback, useEffect, useRef, useState } from "react";
import { Cpu, Database, Download, FileCog, Info, RefreshCw, RotateCcw, Trash2, Upload } from "lucide-react";
import { api, download } from "../api";
import type { Backup, Preset, Settings, UpdateInfo } from "../types";
import { Modal, Spinner, useConfirm, useToast } from "../components/ui";
import { UpdatePanel } from "./Update";

export type TabId = "ai" | "export" | "backup" | "about";

export default function SettingsModal({ onClose, onRestored, initialTab = "ai", update = null, checkNow = false }: { onClose: () => void; onRestored: () => void; initialTab?: TabId; update?: UpdateInfo | null; checkNow?: boolean }) {
  const [tab, setTab] = useState<TabId>(initialTab);
  const tabs = [{ id: "ai", label: "Intelligence artificielle", icon: Cpu }, { id: "export", label: "Export", icon: FileCog }, { id: "backup", label: "Sauvegardes", icon: Database }, { id: "about", label: "À propos", icon: Info }] as const;
  return (
    <Modal title="Réglages" onClose={onClose} width="max-w-3xl">
      <div className="flex gap-6">
        <nav className="w-48 shrink-0 space-y-1">
          {tabs.map((t) => (
            <button key={t.id} onClick={() => setTab(t.id)} className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[13px] ${tab === t.id ? "bg-brand/15 text-ink" : "text-muted hover:bg-raised hover:text-ink"}`}><t.icon size={15} />{t.label}</button>
          ))}
        </nav>
        <div className="min-h-[420px] min-w-0 flex-1">
          {tab === "ai" && <AITab />}{tab === "export" && <ExportTab />}{tab === "backup" && <BackupTab onRestored={onRestored} />}{tab === "about" && <About update={update} checkNow={checkNow} />}
        </div>
      </div>
    </Modal>
  );
}

function useSettings() {
  const [s, setS] = useState<Settings | null>(null);
  const [presets, setPresets] = useState<Record<string, Preset>>({});
  useEffect(() => { api.get<{ settings: Settings; presets: Record<string, Preset> }>("/api/settings").then((r) => { setS(r.settings); setPresets(r.presets); }); }, []);
  return { s, setS, presets };
}

function AITab() {
  const toast = useToast();
  const { s, setS, presets } = useSettings();
  const [key, setKey] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  if (!s) return <Spinner />;
  const preset = presets[s.ai_provider];
  const set = (p: Partial<Settings>) => setS({ ...s, ...p });

  async function detect() {
    if (!s) return;
    setBusy(true); setStatus(null);
    const r = await api.post<{ ok: boolean; error?: string; models: string[] }>("/api/settings/models", { ai_provider: s.ai_provider, ai_base_url: s.ai_base_url || preset?.base_url, ai_api_key: key });
    setBusy(false);
    setModels(r.models);
    setStatus(r.ok ? { ok: true, text: `${r.models.length} modèle(s) disponible(s)` } : { ok: false, text: r.error ?? "Échec" });
    if (r.ok && !s.ai_model && r.models[0]) set({ ai_model: r.models[0] });
  }
  async function save() {
    if (!s) return;
    try {
      const r = await api.put<{ settings: Settings }>("/api/settings", { values: { ai_provider: s.ai_provider, ai_base_url: s.ai_base_url, ai_model: s.ai_model, ai_conventions: s.ai_conventions, ai_api_key: key } });
      setS(r.settings); setKey(""); toast("ok", "Réglages IA enregistrés");
    } catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
  }
  async function clearKey() { const r = await api.put<{ settings: Settings }>("/api/settings", { values: {}, clear_api_key: true }); setS(r.settings); toast("ok", "Clé API supprimée"); }

  return (
    <div className="space-y-4">
      <div>
        <label className="label">Fournisseur</label>
        <select className="input" value={s.ai_provider} onChange={(e) => { set({ ai_provider: e.target.value, ai_base_url: "", ai_model: "" }); setModels([]); setStatus(null); }}>
          {Object.entries(presets).map(([id, p]) => <option key={id} value={id}>{p.label}</option>)}
        </select>
        {s.ai_provider === "ollama" && <p className="mt-1 text-xs text-muted">Modèle local : aucune donnée ne quitte ce poste. Installe <span className="font-mono">ollama</span>, puis <span className="font-mono">ollama pull qwen2.5-coder</span> par exemple.</p>}
      </div>
      <div><label className="label">URL de base</label><input className="input font-mono" value={s.ai_base_url} placeholder={preset?.base_url} onChange={(e) => set({ ai_base_url: e.target.value })} /></div>
      {(preset?.needs_key ?? true) && (
        <div>
          <label className="label">Clé API {s.has_api_key && <span className="ml-1 text-ok">· enregistrée</span>}</label>
          <div className="flex gap-2">
            <input className="input font-mono" type="password" autoComplete="off" value={key} placeholder={s.has_api_key ? "•••••••• (laisser vide pour conserver)" : "sk-…"} onChange={(e) => setKey(e.target.value)} />
            {s.has_api_key && <button className="btn" onClick={clearKey}>Effacer</button>}
          </div>
          <p className="mt-1 text-xs text-muted">Stockée localement dans la base de données du poste, jamais incluse dans les sauvegardes.</p>
        </div>
      )}
      <div>
        <label className="label">Modèle</label>
        <div className="flex gap-2">
          <input className="input font-mono" list="models" value={s.ai_model} onChange={(e) => set({ ai_model: e.target.value })} placeholder="nom du modèle" />
          <datalist id="models">{models.map((m) => <option key={m} value={m} />)}</datalist>
          <button className="btn shrink-0" onClick={detect} disabled={busy}>{busy ? <Spinner /> : <RefreshCw size={14} />} Détecter</button>
        </div>
        {status && <p className={`mt-1 text-xs ${status.ok ? "text-ok" : "text-err"}`}>{status.text}</p>}
      </div>
      <div>
        <label className="label">Conventions de la maison (ajoutées au prompt)</label>
        <textarea className="input min-h-[80px]" value={s.ai_conventions} onChange={(e) => set({ ai_conventions: e.target.value })} placeholder="Ex. : tags en PascalCase avec préfixe (i_ entrées, o_ sorties), commentaires en français…" />
      </div>
      <div className="flex justify-end"><button className="btn btn-primary" onClick={save}>Enregistrer</button></div>
    </div>
  );
}

function ExportTab() {
  const toast = useToast();
  const { s, setS } = useSettings();
  if (!s) return <Spinner />;
  return (
    <div className="space-y-4">
      <div><label className="label">Révision par défaut (Rockwell, SoftwareRevision)</label><input className="input font-mono" value={s.rockwell_revision} onChange={(e) => setS({ ...s, rockwell_revision: e.target.value })} /><p className="mt-1 text-xs text-muted">Doit correspondre (ou être ≤) à la version de Studio 5000 qui importe le fichier, ex. 32.00.</p></div>
      <div><label className="label">Nom du contrôleur par défaut</label><input className="input font-mono" value={s.controller_name} onChange={(e) => setS({ ...s, controller_name: e.target.value })} /></div>
      <div className="flex justify-end"><button className="btn btn-primary" onClick={async () => { await api.put("/api/settings", { values: { rockwell_revision: s.rockwell_revision, controller_name: s.controller_name } }); toast("ok", "Enregistré"); }}>Enregistrer</button></div>
    </div>
  );
}

function BackupTab({ onRestored }: { onRestored: () => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const file = useRef<HTMLInputElement>(null);
  const [list, setList] = useState<Backup[]>([]);
  const [info, setInfo] = useState({ folder: "", data_dir: "" });
  const load = useCallback(() => api.get<{ backups: Backup[]; folder: string; data_dir: string }>("/api/backups").then((r) => { setList(r.backups); setInfo(r); }), []);
  useEffect(() => { void load(); }, [load]);
  const fail = (e: unknown) => toast("err", e instanceof Error ? e.message : String(e));

  async function restore(run: () => Promise<{ restored: Record<string, number> }>, label: string) {
    if (!(await confirm({ title: "Restaurer cette sauvegarde ?", message: `${label}\nLes dossiers et programmes actuels seront remplacés (une sauvegarde « pre-restore » est créée d'abord). Tes réglages et ta clé API sont conservés.`, confirmLabel: "Restaurer", danger: true }))) return;
    try { const r = await run(); toast("ok", `Restauré : ${r.restored.programs ?? 0} programme(s), ${r.restored.folders ?? 0} dossier(s)`); await load(); onRestored(); } catch (e) { fail(e); }
  }
  const kind = { manual: "manuelle", auto: "auto", "pre-restore": "avant restauration" };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <button className="btn btn-primary" onClick={async () => { try { await api.post("/api/backups"); toast("ok", "Sauvegarde créée"); await load(); } catch (e) { fail(e); } }}><Database size={14} /> Sauvegarder maintenant</button>
        <button className="btn" onClick={() => file.current?.click()}><Upload size={14} /> Restaurer depuis un fichier…</button>
        <input ref={file} type="file" accept=".zip" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void restore(() => api.upload("/api/backups/restore", f), `Fichier : ${f.name}`); }} />
      </div>
      <p className="text-xs text-muted">Une sauvegarde automatique est faite chaque jour au démarrage (10 conservées). Dossier : <span className="break-all font-mono">{info.folder}</span></p>
      <div className="card divide-y divide-line">
        {list.map((b) => (
          <div key={b.name} className="flex items-center gap-3 px-3.5 py-2.5 text-[13px]">
            <div className="min-w-0 flex-1"><p className="truncate font-mono text-xs">{b.name}</p><p className="text-xs text-muted">{new Date(b.created).toLocaleString("fr-CA")} · {(b.size / 1024).toFixed(0)} Ko · {kind[b.kind]}</p></div>
            <button className="icon-btn" title="Télécharger" onClick={() => download(`/api/backups/${b.name}/download`, b.name).catch(fail)}><Download size={15} /></button>
            <button className="icon-btn" title="Restaurer" onClick={() => restore(() => api.post(`/api/backups/${b.name}/restore`), b.name)}><RotateCcw size={15} /></button>
            <button className="icon-btn hover:!text-err" title="Supprimer" onClick={async () => { if (await confirm({ title: "Supprimer la sauvegarde ?", message: b.name, danger: true, confirmLabel: "Supprimer" })) { await api.del(`/api/backups/${b.name}`).catch(fail); await load(); } }}><Trash2 size={15} /></button>
          </div>
        ))}
        {!list.length && <p className="py-8 text-center text-[13px] text-muted">Aucune sauvegarde.</p>}
      </div>
    </div>
  );
}

function About({ update, checkNow }: { update: UpdateInfo | null; checkNow: boolean }) {
  const [m, setM] = useState<{ version: string; data_dir: string } | null>(null);
  useEffect(() => { api.get<{ version: string; data_dir: string }>("/api/meta").then(setM); }, []);
  const { s, setS } = useSettings();
  return (
    <div className="space-y-3 text-[13px] leading-relaxed">
      <p className="text-lg font-semibold">AutoLogik <span className="font-mono text-sm text-muted">v{m?.version}</span></p>
      <p className="text-muted">Programmation d'automates assistée par IA : Rockwell (L5X), Siemens (SCL), Schneider (PLCopen XML).</p>
      <UpdatePanel s={s} setS={setS} known={update} autoRun={checkNow} />
      <p><span className="text-muted">Dossier de données :</span> <span className="break-all font-mono text-xs">{m?.data_dir}</span></p>
      <p className="rounded-lg border border-warn/40 bg-warn/10 px-3 py-2 text-xs">Le code généré par l'IA doit toujours être relu, simulé et testé par une personne qualifiée avant mise en service. Cet outil ne remplace pas les logiciels des fabricants ni les validations de sécurité fonctionnelle.</p>
    </div>
  );
}
