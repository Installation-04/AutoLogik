import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Box, Check, AlertCircle, Download, FileCode2, Info, History, Loader2, NotebookPen, ScanSearch, ShieldCheck, Sparkles, Tags as TagsIcon, Undo2, BookMarked } from "lucide-react";
import { api } from "../api";
import type { Content, Issue, Program, Vendor } from "../types";
import { VENDOR_LONG, VERSION_HINTS } from "../types";
import { VendorDot, useToast } from "../components/ui";
import AssistantTab from "./AssistantTab";
import LogicTab from "./LogicTab";
import TagsTab from "./TagsTab";
import AoiTab from "./AoiTab";
import AnalysisTab from "./AnalysisTab";
import NotesTab from "./NotesTab";
import VersionsTab from "./VersionsTab";
import ExportModal from "./ExportModal";
import ReferencesModal from "./ReferencesModal";
import { ACTIONS, setStatus } from "../components/status";

type TabId = "assistant" | "logic" | "aoi" | "tags" | "checks" | "analysis" | "versions" | "notes";
type Save = "saved" | "dirty" | "saving" | "error";

const program_vendor_label = (v: Vendor) => (v === "rockwell" ? "AOI" : "Blocs (FB)");

export default function ProgramView({ initial, onMeta, onOpenSettings }: { initial: Program; onMeta: () => void; onOpenSettings: () => void }) {
  const toast = useToast();
  const [p, setP] = useState<Program>(initial);
  const [tab, setTab] = useState<TabId>(() => (initial.content.routines.length || initial.content.tags.length || initial.content.aois.length ? "logic" : "assistant"));
  const [save, setSave] = useState<Save>("saved");
  const [issues, setIssues] = useState<Issue[]>([]);
  const [exporting, setExporting] = useState(false);
  const [refsOpen, setRefsOpen] = useState(false);
  const [preset, setPreset] = useState<{ scope: "routine" | "aoi"; target: string; n: number } | null>(null);
  const askAi = (scope: "routine" | "aoi", target = "") => { setPreset({ scope, target, n: Date.now() }); setTab("assistant"); };
  // instantané automatique de l'état de l'éditeur avant une opération risquée (IA, renommage global)
  const snapshot = (label: string) => api.post(`/api/programs/${initial.id}/versions`, { label, auto: true, content: latest.current.content }).catch(() => {});
  const [undo, setUndo] = useState<Content | null>(null);
  const pending = useRef<Record<string, unknown>>({});
  const timer = useRef<number>();
  const latest = useRef(p);
  latest.current = p;

  const flush = useCallback(async () => {
    window.clearTimeout(timer.current);
    const body = pending.current;
    if (!Object.keys(body).length) return;
    pending.current = {};
    setSave("saving");
    try {
      await api.patch(`/api/programs/${initial.id}`, body);
      setSave(Object.keys(pending.current).length ? "dirty" : "saved");
      if ("name" in body || "vendor" in body) onMeta();
    } catch (e) {
      pending.current = { ...body, ...pending.current };
      setSave("error");
      toast("err", `Enregistrement impossible : ${e instanceof Error ? e.message : e}`);
    }
  }, [initial.id, onMeta, toast]);

  useEffect(() => () => { void flush(); }, [flush]); // enregistre en quittant le programme

  const patch = useCallback((changes: Partial<Program>) => {
    setP((cur) => ({ ...cur, ...changes }));
    Object.assign(pending.current, changes);
    setSave("dirty");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void flush(), 700);
  }, [flush]);

  // validation (debounce)
  useEffect(() => {
    const t = window.setTimeout(() => {
      api.post<Issue[]>("/api/validate", { vendor: p.vendor, content: p.content }).then(setIssues).catch(() => {});
    }, 450);
    return () => window.clearTimeout(t);
  }, [p.vendor, p.content]);

  // barre d'état + commandes des menus (Exporter, Références de format)
  useEffect(() => {
    const onExport = async () => { await flush(); setExporting(true); };
    const onRefs = () => setRefsOpen(true);
    window.addEventListener(ACTIONS.export, onExport); window.addEventListener(ACTIONS.refs, onRefs);
    return () => { window.removeEventListener(ACTIONS.export, onExport); window.removeEventListener(ACTIONS.refs, onRefs); };
  }, [flush]);
  useEffect(() => { setStatus({ program: { name: p.name, vendor: p.vendor, model: p.plc_model ?? "", version: p.plc_version ?? "" } }); }, [p.name, p.vendor, p.plc_model, p.plc_version]);
  useEffect(() => { setStatus({ save }); }, [save]);
  useEffect(() => { setStatus({ errors: issues.filter((i) => i.level === "error").length, warnings: issues.filter((i) => i.level === "warning").length }); }, [issues]);
  useEffect(() => () => setStatus({ program: null, save: null, errors: 0, warnings: 0 }), []);

  const errors = issues.filter((i) => i.level === "error").length;
  const warnings = issues.filter((i) => i.level === "warning").length;
  useEffect(() => { if (tab === "versions") void flush(); }, [tab, flush]);   // la comparaison se fait sur l'état enregistré
  const setContent = (content: Content) => patch({ content });

  const tabs: { id: TabId; label: string; icon: typeof Sparkles; badge?: React.ReactNode }[] = [
    { id: "assistant", label: "Assistant IA", icon: Sparkles },
    { id: "logic", label: "Logique", icon: FileCode2, badge: p.content.routines.length || undefined },
    { id: "aoi", label: program_vendor_label(p.vendor), icon: Box, badge: p.content.aois.length || undefined },
    { id: "tags", label: "Tags", icon: TagsIcon, badge: p.content.tags.length || undefined },
    { id: "checks", label: "Validation", icon: ShieldCheck, badge: errors ? <span className="rounded-full bg-err/20 px-1.5 text-[11px] font-semibold text-err">{errors}</span> : warnings ? <span className="rounded-full bg-warn/20 px-1.5 text-[11px] font-semibold text-warn">{warnings}</span> : undefined },
    { id: "analysis", label: "Analyse", icon: ScanSearch },
    { id: "versions", label: "Versions", icon: History },
    { id: "notes", label: "Cahier des charges", icon: NotebookPen },
  ];

  const saveLabel = { saved: [<Check key="i" size={13} />, "Enregistré"], dirty: [<span key="i" className="h-1.5 w-1.5 rounded-full bg-brand" />, "Modifié"], saving: [<Loader2 key="i" size={13} className="animate-spin" />, "Enregistrement…"], error: [<AlertCircle key="i" size={13} className="text-err" />, "Erreur"] }[save];

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <header className="flex flex-wrap items-center gap-3 border-b border-line bg-panel px-5 py-3">
        <div className="min-w-0 flex-1">
          <input value={p.name} onChange={(e) => patch({ name: e.target.value })} aria-label="Nom du programme"
            className="w-full truncate bg-transparent text-lg font-semibold tracking-tight outline-none focus:text-brand" />
          <div className="mt-0.5 flex items-center gap-2 text-xs text-muted">
            <VendorDot vendor={p.vendor} />
            <select value={p.vendor} onChange={(e) => patch({ vendor: e.target.value as Vendor })} className="cursor-pointer bg-transparent outline-none hover:text-ink" aria-label="Fabricant">
              {(Object.keys(VENDOR_LONG) as Vendor[]).map((v) => <option key={v} value={v} className="bg-panel">{VENDOR_LONG[v]}</option>)}
            </select>
            <span aria-hidden>·</span>
            <input list="plc-model" value={p.plc_model ?? ""} onChange={(e) => patch({ plc_model: e.target.value })} placeholder="Modèle d'automate"
              className="w-40 bg-transparent outline-none placeholder:text-warn/80 hover:text-ink focus:text-ink" aria-label="Modèle d'automate" />
            <input list="plc-version" value={p.plc_version ?? ""} onChange={(e) => patch({ plc_version: e.target.value })} placeholder={VERSION_HINTS[p.vendor].versionLabel}
              className="w-64 bg-transparent outline-none placeholder:text-warn/80 hover:text-ink focus:text-ink" aria-label="Version du logiciel cible" />
            <button onClick={() => setRefsOpen(true)} className={`flex items-center gap-1 whitespace-nowrap rounded px-1.5 py-0.5 hover:text-ink ${p.format_ref ? "text-ok" : ""}`} title="Références de format : importe un export réel de ta version du logiciel">
              <BookMarked size={12} /> {p.format_ref ? "Référence active" : "Référence de format"}
            </button>
            <datalist id="plc-model">{VERSION_HINTS[p.vendor].model.map((m) => <option key={m} value={m} />)}</datalist>
            <datalist id="plc-version">{VERSION_HINTS[p.vendor].version.map((m) => <option key={m} value={m} />)}</datalist>
          </div>
        </div>
        <span className="flex items-center gap-1.5 text-xs text-muted">{saveLabel[0]}{saveLabel[1]}</span>
        <button className="btn btn-primary" onClick={async () => { await flush(); setExporting(true); }}><Download size={14} /> Exporter</button>
      </header>

      <nav className="flex gap-1 border-b border-line bg-panel px-4" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)}
            className={`-mb-px flex items-center gap-2 border-b-2 px-3.5 py-2.5 text-[13px] font-medium transition-colors ${tab === t.id ? "border-brand text-ink" : "border-transparent text-muted hover:text-ink"}`}>
            <t.icon size={15} /> {t.label}
            {t.badge !== undefined && (typeof t.badge === "number" ? <span className="rounded-full bg-raised px-1.5 text-[11px] text-muted">{t.badge}</span> : t.badge)}
          </button>
        ))}
      </nav>

      {undo && (
        <div className="flex items-center gap-3 border-b border-line bg-brand/10 px-5 py-2 text-[13px]">
          <Sparkles size={14} className="text-brand" /> Proposition de l'IA appliquée.
          <button className="btn !py-0.5" onClick={() => { setContent(undo); setUndo(null); }}><Undo2 size={13} /> Annuler</button>
          <button className="btn-ghost btn !py-0.5 ml-auto" onClick={() => setUndo(null)}>OK</button>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-auto bg-bg">
        {tab === "assistant" && <AssistantTab program={p} onPatch={patch} onApply={(c) => { void snapshot("Avant proposition de l'IA"); setUndo(p.content); setContent(c); setTab("logic"); }} onOpenSettings={onOpenSettings} preset={preset} />}
        {tab === "logic" && <LogicTab program={p} onChange={setContent} onAsk={(t) => askAi("routine", t)} />}
        {tab === "aoi" && <AoiTab program={p} onChange={setContent} onAsk={(t) => askAi("aoi", t)} />}
        {tab === "tags" && <TagsTab program={p} onChange={setContent} onSnapshot={snapshot} />}
        {tab === "checks" && <Checks issues={issues} />}
        {tab === "notes" && <NotesTab program={p} onPatch={patch} onChange={setContent} />}
        {tab === "versions" && <VersionsTab program={p} onRestored={(c) => { setP((cur) => ({ ...cur, content: c })); latest.current = { ...latest.current, content: c }; }} />}
        {tab === "analysis" && <AnalysisTab program={p} />}
      </div>
      {refsOpen && <ReferencesModal program={p} onClose={() => setRefsOpen(false)} onSelect={(id) => patch({ format_ref: id })} />}
      {exporting && <ExportModal program={p} onClose={() => setExporting(false)} />}
    </div>
  );
}

function Checks({ issues }: { issues: Issue[] }) {
  if (!issues.length) {
    return <div className="mx-auto mt-16 max-w-md text-center"><ShieldCheck size={36} className="mx-auto text-ok" /><p className="mt-3 font-medium">Aucun problème détecté</p><p className="mt-1 text-[13px] text-muted">Ces contrôles sont statiques : ils ne remplacent ni la compilation dans l'IDE du fabricant, ni la revue et les essais sur la machine.</p></div>;
  }
  const icon = { error: <AlertCircle size={16} className="text-err" />, warning: <AlertTriangle size={16} className="text-warn" />, info: <Info size={16} className="text-brand" /> };
  return (
    <div className="mx-auto max-w-3xl space-y-2 p-6">
      {issues.map((i, k) => (
        <div key={k} className="card flex items-start gap-3 px-4 py-3">
          <span className="mt-0.5">{icon[i.level]}</span>
          <div className="min-w-0"><p className="text-[13px] leading-snug">{i.message}</p>{i.where && <p className="mt-0.5 font-mono text-[11px] text-muted">{i.where}</p>}</div>
        </div>
      ))}
      <p className="pt-2 text-xs text-muted">Les erreurs bloquent l'export. Les avertissements sont à vérifier (ex. tag contrôleur déclaré ailleurs).</p>
    </div>
  );
}
