import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BookOpen, Bug, Database, Download, FilePlus2, FolderPlus, Info, Monitor, Moon, PanelLeft, RefreshCw, Settings as SettingsIcon, Sun, Upload } from "lucide-react";
import { api, openExternal } from "./api";
import type { Folder, Program, ProgramMeta, Settings } from "./types";
import { ConfirmProvider, Spinner, ToastProvider, useToast } from "./components/ui";
import Sidebar from "./components/Sidebar";
import Welcome from "./views/Welcome";
import ProgramView from "./views/ProgramView";
import NewProgramModal from "./views/NewProgramModal";
import SettingsModal, { type TabId } from "./views/SettingsModal";
import { CommandBar, MenuBar, StatusBar, type Menu } from "./components/AppChrome";
import { ACTIONS, fire } from "./components/status";
import { UpdateBanner, useUpdate } from "./views/Update";

function Shell() {
  const toast = useToast();
  const [folders, setFolders] = useState<Folder[]>([]);
  const [programs, setPrograms] = useState<ProgramMeta[]>([]);
  const [selected, setSelected] = useState<string | null>(() => localStorage.getItem("al.selected"));
  const [program, setProgram] = useState<Program | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [newIn, setNewIn] = useState<{ folder: string | null } | null>(null);
  const [settings, setSettings] = useState(false);
  const [mode, setMode] = useState<"system" | "light" | "dark">(() => { const t = localStorage.getItem("al.theme"); return t === "light" || t === "dark" ? t : "system"; });
  const [sysDark, setSysDark] = useState(() => window.matchMedia("(prefers-color-scheme: dark)").matches);
  const light = mode === "system" ? !sysDark : mode === "light";
  const [sidebar, setSidebar] = useState(() => localStorage.getItem("al.sidebar") !== "0");
  const [checkNow, setCheckNow] = useState(false);
  const [ai, setAi] = useState("");
  const [version, setVersion] = useState("");
  const [autoCheck, setAutoCheck] = useState(false);
  const [settingsTab, setSettingsTab] = useState<TabId>("ai");
  const upd = useUpdate(autoCheck);
  const fileRef = useRef<HTMLInputElement>(null);
  const importFolder = useRef<string | null>(null);

  useEffect(() => { api.get<{ settings: Settings }>("/api/settings").then((r) => setAutoCheck(r.settings.update_check !== "off")).catch(() => undefined); }, []);
  useEffect(() => { const q = window.matchMedia("(prefers-color-scheme: dark)"); const f = () => setSysDark(q.matches); q.addEventListener("change", f); return () => q.removeEventListener("change", f); }, []);
  useEffect(() => { document.documentElement.classList.toggle("light", light); document.documentElement.classList.toggle("dark", !light); }, [light]);
  useEffect(() => { if (mode === "system") localStorage.removeItem("al.theme"); else localStorage.setItem("al.theme", mode); }, [mode]);
  useEffect(() => { localStorage.setItem("al.sidebar", sidebar ? "1" : "0"); }, [sidebar]);
  const loadMeta = useCallback(() => {
    api.get<{ version: string }>("/api/meta").then((m) => setVersion(m.version)).catch(() => undefined);
    api.get<{ settings: Settings }>("/api/settings").then((r) => setAi([r.settings.ai_provider, r.settings.ai_model].filter(Boolean).join(" · "))).catch(() => undefined);
  }, []);
  useEffect(() => { loadMeta(); }, [loadMeta]);

  const reload = useCallback(async () => {
    const t = await api.get<{ folders: Folder[]; programs: ProgramMeta[] }>("/api/tree");
    setFolders(t.folders); setPrograms(t.programs); setLoaded(true);
  }, []);
  useEffect(() => { reload().catch((e) => toast("err", String(e.message ?? e))); }, [reload, toast]);

  useEffect(() => {
    if (selected) localStorage.setItem("al.selected", selected); else localStorage.removeItem("al.selected");
    if (!selected) { setProgram(null); return; }
    let live = true;
    api.get<Program>(`/api/programs/${selected}`).then((p) => live && setProgram(p)).catch(() => { if (live) { setSelected(null); setProgram(null); } });
    return () => { live = false; };
  }, [selected]);

  async function samples() {
    try { await api.post("/api/samples"); await reload(); toast("ok", "Exemples ajoutés dans le dossier « Exemples »"); } catch (e) { toast("err", String(e instanceof Error ? e.message : e)); }
  }
  async function importFile(f: File) {
    try {
      const p = await api.upload<ProgramMeta>(`/api/import/l5x${importFolder.current ? `?folder_id=${importFolder.current}` : ""}`, f);
      await reload(); setSelected(p.id); toast("ok", `Importé : ${p.name}`);
    } catch (e) { toast("err", String(e instanceof Error ? e.message : e)); }
  }
  const askImport = (folder: string | null) => { importFolder.current = folder; fileRef.current?.click(); };

  useEffect(() => {
    const t = program ? `${program.name} — AutoLogik` : "AutoLogik";
    document.title = t;
    try { void (window as unknown as { pywebview?: { api?: { set_title?: (t: string) => unknown } } }).pywebview?.api?.set_title?.(t); } catch { /* navigateur : pas de pont */ }
  }, [program?.name]); // eslint-disable-line react-hooks/exhaustive-deps

  const openSettings = (tab: TabId = "ai", check = false) => { setSettingsTab(tab); setCheckNow(check); setSettings(true); };
  const closeSettings = () => { setSettings(false); setCheckNow(false); loadMeta(); };
  const noDialog = () => !document.querySelector("[role=dialog]");

  const menus: Menu[] = useMemo(() => [
    { label: "Fichier", items: [
      { label: "Nouveau programme…", icon: FilePlus2, shortcut: "Ctrl+N", run: () => setNewIn({ folder: null }) },
      { label: "Nouveau dossier", icon: FolderPlus, shortcut: "Ctrl+Maj+N", run: () => fire(ACTIONS.newFolder) },
      { sep: true },
      { label: "Importer un fichier L5X…", icon: Upload, shortcut: "Ctrl+O", run: () => askImport(null) },
      { label: "Exporter le programme…", icon: Download, shortcut: "Ctrl+E", disabled: !program, run: () => fire(ACTIONS.export) },
      { sep: true },
      { label: "Sauvegardes et restauration…", icon: Database, run: () => openSettings("backup") },
      { label: "Réglages…", icon: SettingsIcon, shortcut: "Ctrl+,", run: () => openSettings() },
    ] },
    { label: "Affichage", items: [
      { label: "Barre latérale", icon: PanelLeft, shortcut: "Ctrl+B", checked: sidebar, run: () => setSidebar((v) => !v) },
      { sep: true },
      { label: "Thème du système", icon: Monitor, checked: mode === "system", run: () => setMode("system") },
      { label: "Thème clair", icon: Sun, checked: mode === "light", run: () => setMode("light") },
      { label: "Thème sombre", icon: Moon, checked: mode === "dark", run: () => setMode("dark") },
    ] },
    { label: "Outils", items: [
      { label: "Références de format…", disabled: !program, run: () => fire(ACTIONS.refs) },
      { label: "Ajouter les programmes d'exemple", run: () => void samples() },
      { sep: true },
      { label: "Réglages de l'IA…", icon: SettingsIcon, run: () => openSettings("ai") },
    ] },
    { label: "Aide", items: [
      { label: "Rechercher des mises à jour…", icon: RefreshCw, run: () => openSettings("about", true) },
      { sep: true },
      { label: "Documentation", icon: BookOpen, run: () => openExternal("https://github.com/Installation-04/AutoLogik/blob/main/README.fr.md") },
      { label: "Signaler un problème", icon: Bug, run: () => openExternal("https://github.com/Installation-04/AutoLogik/issues") },
      { sep: true },
      { label: "À propos d'AutoLogik", icon: Info, run: () => openSettings("about") },
    ] },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  ], [program, sidebar, mode]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      const k = e.key.toLowerCase();
      const run = (f: () => void) => { if (!noDialog()) return; e.preventDefault(); f(); };
      if (k === "n") run(() => (e.shiftKey ? fire(ACTIONS.newFolder) : setNewIn({ folder: null })));
      else if (k === "o") run(() => askImport(null));
      else if (k === "e" && program) run(() => fire(ACTIONS.export));
      else if (k === ",") run(() => openSettings());
      else if (k === "b") run(() => setSidebar((v) => !v));
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [program]);

  return (
    <div className="flex h-screen flex-col">
      <MenuBar menus={menus} />
      <CommandBar items={[
        { label: "Nouveau", icon: FilePlus2, primary: true, run: () => setNewIn({ folder: null }), title: "Nouveau programme (Ctrl+N)" },
        { label: "Importer", icon: Upload, run: () => askImport(null), title: "Importer un fichier L5X (Ctrl+O)" },
        { label: "Exporter", icon: Download, disabled: !program, run: () => fire(ACTIONS.export), title: "Exporter le programme (Ctrl+E)" },
        { sep: true, label: "", icon: Info, run: () => undefined },
        { label: "Réglages", icon: SettingsIcon, run: () => openSettings(), title: "Réglages (Ctrl+,)" },
      ]} />
      <div className="flex min-h-0 flex-1">
      {sidebar && <Sidebar folders={folders} programs={programs} selectedId={selected}
        onSelect={setSelected} onReload={() => void reload()} onNewProgram={(f) => setNewIn({ folder: f })} onImport={askImport}
        onDeleted={(ids) => { if (selected && ids.includes(selected)) setSelected(null); }} />}
      <main className="flex min-w-0 flex-1 flex-col bg-bg">
        <UpdateBanner info={upd.info} onDetails={() => openSettings("about")} />
        <div className="min-h-0 flex-1">
        {!loaded ? <div className="flex h-full items-center justify-center"><Spinner size={20} /></div>
          : program && program.id === selected ? <ProgramView key={program.id} initial={program} onMeta={() => void reload()} onOpenSettings={() => openSettings()} />
          : selected ? <div className="flex h-full items-center justify-center"><Spinner size={20} /></div>
          : <Welcome empty={programs.length === 0} onNew={() => setNewIn({ folder: null })} onSamples={samples} onImport={() => askImport(null)} onSettings={() => openSettings()} />}
        </div>
      </main>
      </div>
      <StatusBar version={version} ai={ai} update={upd.info?.available ? upd.info.latest : null} onUpdate={() => openSettings("about")} />
      <input ref={fileRef} type="file" accept=".l5x,.xml" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void importFile(f); }} />
      {newIn && <NewProgramModal folders={folders} folderId={newIn.folder} onClose={() => setNewIn(null)} onCreated={async (id) => { setNewIn(null); await reload(); setSelected(id); }} />}
      {settings && <SettingsModal initialTab={settingsTab} update={upd.info} checkNow={checkNow} onClose={closeSettings} onRestored={() => { setSelected(null); void reload(); }} />}
    </div>
  );
}

export default function App() {
  return <ToastProvider><ConfirmProvider><Shell /></ConfirmProvider></ToastProvider>;
}
