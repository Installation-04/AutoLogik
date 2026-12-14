import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronRight, Copy, FilePlus2, Folder as FolderIcon, FolderOpen, FolderPlus, MoreHorizontal, Pencil, Search, Settings, Sun, Moon, Trash2, Upload } from "lucide-react";
import { api } from "../api";
import type { Folder, ProgramMeta } from "../types";
import { VendorDot, useConfirm, useToast } from "./ui";

type Target = { kind: "folder" | "program"; id: string } | { kind: "root"; id: null };
type Drag = { kind: "folder" | "program"; id: string };

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
      <rect width="32" height="32" rx="8" fill="rgb(var(--c-brand))" />
      <path d="M6 11h6M20 11h6M12 7v8M20 7v8M6 21h4M22 21h4M10 17v8M22 17v8" stroke="#0b0f14" strokeWidth="2.4" strokeLinecap="round" fill="none" />
    </svg>
  );
}

export default function Sidebar(props: {
  folders: Folder[]; programs: ProgramMeta[]; selectedId: string | null; light: boolean;
  onSelect: (id: string) => void; onReload: () => void; onNewProgram: (folderId: string | null) => void;
  onImport: (folderId: string | null) => void; onSettings: () => void; onToggleTheme: () => void; onDeleted: (programIds: string[]) => void;
}) {
  const { folders, programs, selectedId } = props;
  const confirm = useConfirm();
  const toast = useToast();
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set(JSON.parse(localStorage.getItem("al.expanded") ?? "[]")));
  const [query, setQuery] = useState("");
  const [menu, setMenu] = useState<{ x: number; y: number; t: Target } | null>(null);
  const [renaming, setRenaming] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState<string | null>(null);
  const drag = useRef<Drag | null>(null);

  useEffect(() => { localStorage.setItem("al.expanded", JSON.stringify([...expanded])); }, [expanded]);
  useEffect(() => {
    const close = () => setMenu(null);
    window.addEventListener("click", close);
    window.addEventListener("blur", close);
    return () => { window.removeEventListener("click", close); window.removeEventListener("blur", close); };
  }, []);

  const toggle = (id: string, force?: boolean) => setExpanded((s) => { const n = new Set(s); (force ?? !n.has(id)) ? n.add(id) : n.delete(id); return n; });
  const fail = (e: unknown) => toast("err", e instanceof Error ? e.message : String(e));

  async function newFolder(parent: string | null) {
    try {
      const f = await api.post<Folder>("/api/folders", { name: "Nouveau dossier", parent_id: parent });
      if (parent) toggle(parent, true);
      props.onReload();
      setRenaming(f.id);
    } catch (e) { fail(e); }
  }
  async function rename(t: Drag, name: string) {
    setRenaming(null);
    name = name.trim();
    if (!name) return;
    try { await api.patch(t.kind === "folder" ? `/api/folders/${t.id}` : `/api/programs/${t.id}`, { name }); props.onReload(); } catch (e) { fail(e); }
  }
  async function remove(t: Drag) {
    const childIds = (id: string): string[] => folders.filter((f) => f.parent_id === id).flatMap((f) => [f.id, ...childIds(f.id)]);
    const ids = t.kind === "folder" ? [t.id, ...childIds(t.id)] : [];
    const progs = t.kind === "program" ? [t.id] : programs.filter((p) => p.folder_id && ids.includes(p.folder_id)).map((p) => p.id);
    const name = t.kind === "folder" ? folders.find((f) => f.id === t.id)?.name : programs.find((p) => p.id === t.id)?.name;
    const ok = await confirm({
      title: t.kind === "folder" ? "Supprimer le dossier ?" : "Supprimer le programme ?", danger: true, confirmLabel: "Supprimer",
      message: t.kind === "folder" ? `« ${name} » et tout son contenu (${progs.length} programme${progs.length > 1 ? "s" : ""}) seront supprimés. Pense à faire une sauvegarde.` : `« ${name} » sera supprimé définitivement.`,
    });
    if (!ok) return;
    try { await (t.kind === "folder" ? api.del(`/api/folders/${t.id}`) : api.del(`/api/programs/${t.id}`)); props.onDeleted(progs); props.onReload(); } catch (e) { fail(e); }
  }
  async function duplicate(id: string) {
    try { const p = await api.post<ProgramMeta>(`/api/programs/${id}/duplicate`); props.onReload(); props.onSelect(p.id); } catch (e) { fail(e); }
  }
  async function drop(target: string | null) {
    const d = drag.current;
    drag.current = null;
    setDragOver(null);
    if (!d) return;
    try {
      if (d.kind === "folder") await api.patch(`/api/folders/${d.id}`, { move: true, parent_id: target });
      else await api.patch(`/api/programs/${d.id}`, { move: true, folder_id: target });
      if (target) toggle(target, true);
      props.onReload();
    } catch (e) { fail(e); }
  }

  const q = query.trim().toLowerCase();
  const matches = useMemo(() => (q ? programs.filter((p) => p.name.toLowerCase().includes(q)) : []), [q, programs]);
  const pathOf = (fid: string | null): string => {
    const parts: string[] = [];
    for (let cur = fid; cur;) { const f = folders.find((x) => x.id === cur); if (!f) break; parts.unshift(f.name); cur = f.parent_id; }
    return parts.join(" / ");
  };

  const NameCell = ({ t, name }: { t: Drag; name: string }) =>
    renaming === t.id ? (
      <input autoFocus defaultValue={name} className="input !py-0.5" onClick={(e) => e.stopPropagation()}
        onFocus={(e) => e.currentTarget.select()} onBlur={(e) => rename(t, e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") rename(t, e.currentTarget.value); if (e.key === "Escape") setRenaming(null); }} />
    ) : <span className="truncate">{name}</span>;

  const rowMenu = (e: React.MouseEvent, t: Target) => { e.preventDefault(); e.stopPropagation(); setMenu({ x: e.clientX, y: e.clientY, t }); };

  function renderLevel(parent: string | null, depth: number): React.ReactNode {
    const fs = folders.filter((f) => f.parent_id === parent).sort((a, b) => a.name.localeCompare(b.name));
    const ps = programs.filter((p) => p.folder_id === parent).sort((a, b) => a.name.localeCompare(b.name));
    return (
      <>
        {fs.map((f) => {
          const open = expanded.has(f.id);
          return (
            <div key={f.id}>
              <div draggable onDragStart={(e) => { drag.current = { kind: "folder", id: f.id }; e.dataTransfer.effectAllowed = "move"; }}
                onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setDragOver(f.id); }} onDragLeave={() => setDragOver(null)}
                onDrop={(e) => { e.preventDefault(); e.stopPropagation(); drop(f.id); }}
                onClick={() => toggle(f.id)} onDoubleClick={() => setRenaming(f.id)} onContextMenu={(e) => rowMenu(e, { kind: "folder", id: f.id })}
                className={`group flex cursor-pointer items-center gap-1.5 rounded-md py-1 pr-1 text-[13px] hover:bg-raised ${dragOver === f.id ? "bg-brand/15 ring-1 ring-brand/50" : ""}`}
                style={{ paddingLeft: 6 + depth * 14 }}>
                <ChevronRight size={14} className={`shrink-0 text-muted transition-transform ${open ? "rotate-90" : ""}`} />
                {open ? <FolderOpen size={15} className="shrink-0 text-brand" /> : <FolderIcon size={15} className="shrink-0 text-brand" />}
                <NameCell t={{ kind: "folder", id: f.id }} name={f.name} />
                <button className="icon-btn ml-auto !p-0.5 opacity-0 group-hover:opacity-100" onClick={(e) => rowMenu(e, { kind: "folder", id: f.id })} aria-label="Actions"><MoreHorizontal size={14} /></button>
              </div>
              {open && renderLevel(f.id, depth + 1)}
            </div>
          );
        })}
        {ps.map((p) => (
          <div key={p.id} draggable onDragStart={(e) => { drag.current = { kind: "program", id: p.id }; e.dataTransfer.effectAllowed = "move"; }}
            onClick={() => props.onSelect(p.id)} onDoubleClick={() => setRenaming(p.id)} onContextMenu={(e) => rowMenu(e, { kind: "program", id: p.id })}
            className={`group flex cursor-pointer items-center gap-2 rounded-md py-1 pr-1 text-[13px] ${selectedId === p.id ? "bg-brand/15 text-ink" : "text-ink/90 hover:bg-raised"}`}
            style={{ paddingLeft: 24 + depth * 14 }}>
            <VendorDot vendor={p.vendor} />
            <NameCell t={{ kind: "program", id: p.id }} name={p.name} />
            <button className="icon-btn ml-auto !p-0.5 opacity-0 group-hover:opacity-100" onClick={(e) => rowMenu(e, { kind: "program", id: p.id })} aria-label="Actions"><MoreHorizontal size={14} /></button>
          </div>
        ))}
      </>
    );
  }

  const menuItems = (t: Target) => {
    const here = t.kind === "folder" ? t.id : null;
    const base = [
      { icon: FilePlus2, label: "Nouveau programme ici", run: () => props.onNewProgram(here) },
      { icon: FolderPlus, label: "Nouveau sous-dossier", run: () => newFolder(here) },
      { icon: Upload, label: "Importer un L5X ici…", run: () => props.onImport(here) },
    ];
    if (t.kind === "root") return base;
    const mine = [{ icon: Pencil, label: "Renommer", run: () => setRenaming(t.id) }];
    if (t.kind === "program") mine.push({ icon: Copy, label: "Dupliquer", run: () => duplicate(t.id) });
    return [...(t.kind === "folder" ? base : []), ...mine, { icon: Trash2, label: "Supprimer", run: () => remove(t as Drag), danger: true } as never];
  };

  return (
    <aside className="flex h-full w-[290px] shrink-0 flex-col border-r border-line bg-panel">
      <div className="flex items-center gap-2.5 px-4 pb-3 pt-4">
        <Logo />
        <div className="leading-tight"><div className="text-[15px] font-bold tracking-tight">AutoLogik</div><div className="text-[11px] text-muted">Programmation PLC assistée par IA</div></div>
      </div>
      <div className="space-y-2 px-3 pb-2">
        <div className="relative">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
          <input className="input !pl-8" placeholder="Rechercher un programme…" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <div className="flex gap-1.5">
          <button className="btn btn-primary flex-1" onClick={() => props.onNewProgram(null)}><FilePlus2 size={14} /> Programme</button>
          <button className="btn" onClick={() => newFolder(null)} title="Nouveau dossier"><FolderPlus size={14} /></button>
          <button className="btn" onClick={() => props.onImport(null)} title="Importer un fichier L5X"><Upload size={14} /></button>
        </div>
      </div>

      <div className={`min-h-0 flex-1 overflow-auto px-2 pb-2 ${dragOver === "root" ? "bg-brand/5" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver("root"); }} onDragLeave={() => setDragOver(null)} onDrop={(e) => { e.preventDefault(); drop(null); }}
        onContextMenu={(e) => rowMenu(e, { kind: "root", id: null })}>
        {q ? (
          matches.length ? matches.map((p) => (
            <div key={p.id} onClick={() => props.onSelect(p.id)} className={`flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 hover:bg-raised ${selectedId === p.id ? "bg-brand/15" : ""}`}>
              <VendorDot vendor={p.vendor} /><div className="min-w-0"><div className="truncate text-[13px]">{p.name}</div><div className="truncate text-[11px] text-muted">{pathOf(p.folder_id) || "Racine"}</div></div>
            </div>
          )) : <p className="px-3 py-6 text-center text-xs text-muted">Aucun résultat</p>
        ) : folders.length + programs.length === 0 ? (
          <p className="px-4 py-8 text-center text-xs leading-relaxed text-muted">Aucun programme.<br />Crée un dossier et un programme pour commencer.</p>
        ) : renderLevel(null, 0)}
      </div>

      <div className="flex items-center justify-between border-t border-line px-3 py-2.5">
        <button className="btn-ghost btn !px-2" onClick={props.onSettings}><Settings size={15} /> Paramètres</button>
        <button className="icon-btn" onClick={props.onToggleTheme} aria-label="Changer de thème">{props.light ? <Moon size={16} /> : <Sun size={16} />}</button>
      </div>

      {menu && (
        <div className="fade-in fixed z-[70] min-w-[200px] rounded-lg border border-line bg-panel p-1 shadow-2xl" style={{ left: Math.min(menu.x, window.innerWidth - 220), top: Math.min(menu.y, window.innerHeight - 200) }} onClick={(e) => e.stopPropagation()}>
          {menuItems(menu.t).map((it: { icon: typeof Pencil; label: string; run: () => void; danger?: boolean }) => (
            <button key={it.label} className={`flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-[13px] hover:bg-raised ${it.danger ? "text-err" : ""}`} onClick={() => { setMenu(null); it.run(); }}>
              <it.icon size={14} /> {it.label}
            </button>
          ))}
        </div>
      )}
    </aside>
  );
}
