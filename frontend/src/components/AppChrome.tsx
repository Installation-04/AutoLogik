import { useEffect, useRef, useState } from "react";
import { AlertCircle, AlertTriangle, ArrowUpCircle, Check, Loader2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useStatus } from "./status";

export interface MenuItem { label?: string; shortcut?: string; icon?: LucideIcon; checked?: boolean; disabled?: boolean; sep?: boolean; run?: () => void }
export interface Menu { label: string; items: MenuItem[] }

/** Barre de menus à la Windows : survol pour passer d'un menu à l'autre, Échap pour fermer, flèches gauche/droite. */
export function MenuBar({ menus }: { menus: Menu[] }) {
  const [open, setOpen] = useState<number | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (open === null) return;
    const away = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(null); };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(null);
      if (e.key === "ArrowRight") setOpen((o) => (o === null ? o : (o + 1) % menus.length));
      if (e.key === "ArrowLeft") setOpen((o) => (o === null ? o : (o + menus.length - 1) % menus.length));
    };
    const close = () => setOpen(null);
    window.addEventListener("mousedown", away); window.addEventListener("keydown", key); window.addEventListener("blur", close);
    return () => { window.removeEventListener("mousedown", away); window.removeEventListener("keydown", key); window.removeEventListener("blur", close); };
  }, [open, menus.length]);
  return (
    <div ref={ref} role="menubar" className="chrome relative flex h-[30px] shrink-0 items-center gap-0.5 border-b border-line bg-panel px-1.5">
      {menus.map((m, i) => (
        <div key={m.label} className="relative">
          <button role="menuitem" aria-haspopup="menu" aria-expanded={open === i}
            className={`rounded-lg px-2.5 py-[3px] text-[13px] hover:bg-raised ${open === i ? "bg-raised" : ""}`}
            onClick={() => setOpen(open === i ? null : i)} onMouseEnter={() => open !== null && setOpen(i)}>{m.label}</button>
          {open === i && (
            <div role="menu" className="menu-pop absolute left-0 top-[27px] z-[80] min-w-[250px]">
              {m.items.map((it, k) => it.sep ? <div key={k} className="menu-sep" /> : (
                <button key={k} role="menuitem" disabled={it.disabled} className="menu-item" onClick={() => { setOpen(null); it.run?.(); }}>
                  <span className="flex w-4 shrink-0 justify-center text-muted">{it.checked ? <Check size={14} /> : it.icon ? <it.icon size={14} /> : null}</span>
                  <span className="flex-1">{it.label}</span>
                  {it.shortcut && <span className="pl-6 text-xs text-muted">{it.shortcut}</span>}
                </button>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export interface Command { label: string; icon: LucideIcon; run: () => void; disabled?: boolean; primary?: boolean; title?: string; sep?: boolean }

/** Barre de commandes (style « command bar » de Windows 11) : actions fréquentes avec icône + libellé. */
export function CommandBar({ items }: { items: Command[] }) {
  return (
    <div role="toolbar" className="chrome flex h-[38px] shrink-0 items-center gap-0.5 border-b border-line bg-panel px-2">
      {items.map((c, i) => c.sep ? <span key={i} className="mx-1.5 h-5 w-px bg-line" /> : (
        <button key={c.label} className="cmd" disabled={c.disabled} title={c.title} onClick={c.run}>
          <c.icon size={16} className={c.primary ? "text-brand" : ""} />{c.label}
        </button>
      ))}
    </div>
  );
}

/** Barre d'état : programme ouvert, enregistrement, contrôles, modèle d'IA, version. */
export function StatusBar({ version, ai, update, onUpdate }: { version: string; ai: string; update: string | null; onUpdate: () => void }) {
  const s = useStatus();
  const save = s.save && {
    saved: [<Check key="i" size={12} />, "Enregistré"], dirty: [<span key="i" className="h-1.5 w-1.5 rounded-full bg-brand" />, "Modifié"],
    saving: [<Loader2 key="i" size={12} className="animate-spin" />, "Enregistrement…"], error: [<AlertCircle key="i" size={12} className="text-err" />, "Erreur d'enregistrement"],
  }[s.save];
  return (
    <div className="chrome flex h-6 shrink-0 items-center gap-4 border-t border-line bg-panel px-3 text-[12px] text-muted">
      {s.program ? <span className="truncate text-ink/80">{s.program.name}{s.program.model && ` · ${s.program.model}`}{s.program.version && ` · ${s.program.version}`}</span> : <span>Prêt</span>}
      {save && <span className="flex items-center gap-1.5">{save[0]}{save[1]}</span>}
      {s.program && (s.errors > 0 || s.warnings > 0
        ? <span className="flex items-center gap-2">{s.errors > 0 && <span className="flex items-center gap-1 text-err"><AlertCircle size={12} />{s.errors}</span>}{s.warnings > 0 && <span className="flex items-center gap-1 text-warn"><AlertTriangle size={12} />{s.warnings}</span>}</span>
        : <span className="flex items-center gap-1"><Check size={12} className="text-ok" />Aucun problème</span>)}
      <span className="ml-auto" />
      {update && <button className="flex items-center gap-1 text-brand hover:underline" onClick={onUpdate}><ArrowUpCircle size={12} />v{update} disponible</button>}
      <span title="Modèle d'IA configuré" className="truncate">IA : {ai || "non configurée"}</span>
      <span>v{version}</span>
    </div>
  );
}
