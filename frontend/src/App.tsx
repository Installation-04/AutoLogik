import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Folder, Program, ProgramMeta, Settings } from "./types";
import { ConfirmProvider, Spinner, ToastProvider, useToast } from "./components/ui";
import Sidebar from "./components/Sidebar";
import Welcome from "./views/Welcome";
import ProgramView from "./views/ProgramView";
import NewProgramModal from "./views/NewProgramModal";
import SettingsModal from "./views/SettingsModal";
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
  const [light, setLight] = useState(() => localStorage.getItem("al.theme") === "light");
  const [autoCheck, setAutoCheck] = useState(false);
  const [settingsTab, setSettingsTab] = useState<"ai" | "about">("ai");
  const upd = useUpdate(autoCheck);
  const fileRef = useRef<HTMLInputElement>(null);
  const importFolder = useRef<string | null>(null);

  useEffect(() => { api.get<{ settings: Settings }>("/api/settings").then((r) => setAutoCheck(r.settings.update_check !== "off")).catch(() => undefined); }, []);
  useEffect(() => { document.documentElement.classList.toggle("light", light); document.documentElement.classList.toggle("dark", !light); localStorage.setItem("al.theme", light ? "light" : "dark"); }, [light]);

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

  return (
    <div className="flex h-screen">
      <Sidebar folders={folders} programs={programs} selectedId={selected} light={light}
        onSelect={setSelected} onReload={() => void reload()} onNewProgram={(f) => setNewIn({ folder: f })} onImport={askImport}
        onSettings={() => setSettings(true)} onToggleTheme={() => setLight((v) => !v)}
        onDeleted={(ids) => { if (selected && ids.includes(selected)) setSelected(null); }} />
      <main className="flex min-w-0 flex-1 flex-col bg-bg">
        <UpdateBanner info={upd.info} onDetails={() => { setSettingsTab("about"); setSettings(true); }} />
        <div className="min-h-0 flex-1">
        {!loaded ? <div className="flex h-full items-center justify-center"><Spinner size={20} /></div>
          : program && program.id === selected ? <ProgramView key={program.id} initial={program} onMeta={() => void reload()} onOpenSettings={() => setSettings(true)} />
          : selected ? <div className="flex h-full items-center justify-center"><Spinner size={20} /></div>
          : <Welcome empty={programs.length === 0} onNew={() => setNewIn({ folder: null })} onSamples={samples} onImport={() => askImport(null)} onSettings={() => setSettings(true)} />}
        </div>
      </main>
      <input ref={fileRef} type="file" accept=".l5x,.xml" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void importFile(f); }} />
      {newIn && <NewProgramModal folders={folders} folderId={newIn.folder} onClose={() => setNewIn(null)} onCreated={async (id) => { setNewIn(null); await reload(); setSelected(id); }} />}
      {settings && <SettingsModal initialTab={settingsTab} update={upd.info} onClose={() => setSettings(false)} onRestored={() => { setSelected(null); void reload(); }} />}
    </div>
  );
}

export default function App() {
  return <ToastProvider><ConfirmProvider><Shell /></ConfirmProvider></ToastProvider>;
}
