import { useEffect, useState } from "react";
import { Plus, Sparkles, Trash2, Zap } from "lucide-react";
import { api } from "../api";
import type { AOI, FbdGraph, LadderRung, Language, Routine, Tag, Vendor } from "../types";
import CodeEditor from "../components/CodeEditor";
import Fbd from "../components/Fbd";
import Ladder from "../components/Ladder";
import SimPanel from "../components/SimPanel";
import { useConfirm } from "../components/ui";

const PLACEHOLDER: Record<Language, string> = {
  RLL: "// Un échelon par instruction, terminée par ;\n// Une ligne // avant l'échelon sert de commentaire\n[XIC(Start),XIC(Motor_Run)]XIC(Stop)OTE(Motor_Run);",
  ST: "// Texte structuré (IEC 61131-3)\nIF Start AND NOT Stop THEN\n    Motor := TRUE;\nEND_IF;",
  FBD: "// Un réseau par instruction terminée par ;\nRun_Req := OR(AND(Start, NOT(Stop)), Run_Req);\nT1: TON(IN := Run_Req, PT := T#3s);\nMotor := T1.Q;",
};
const LANG_NAME: Record<Language, string> = { RLL: "Ladder", ST: "ST", FBD: "FBD" };

export default function RoutinesEditor({ vendor, routines, aois, onChange, onAsk, emptyTitle, defaultMain, simTags }: {
  vendor: Vendor; routines: Routine[]; aois: AOI[]; onChange: (r: Routine[]) => void; onAsk?: (target?: string) => void; emptyTitle?: string; defaultMain?: string; simTags?: Tag[];
}) {
  const confirm = useConfirm();
  const [idx, setIdx] = useState(0);
  const [rungs, setRungs] = useState<LadderRung[]>([]);
  const [graph, setGraph] = useState<FbdGraph | null>(null);
  const [sim, setSim] = useState(false);
  const r: Routine | undefined = routines[Math.min(idx, routines.length - 1)];

  useEffect(() => { if (idx >= routines.length && routines.length) setIdx(routines.length - 1); }, [routines.length, idx]);
  useEffect(() => {
    if (!r || r.language === "ST") return;
    const t = window.setTimeout(() => {
      if (r.language === "RLL") api.post<{ rungs: LadderRung[] }>("/api/ladder", { code: r.code }).then((x) => setRungs(x.rungs)).catch(() => {});
      else api.post<FbdGraph>("/api/fbd", { code: r.code, aois }).then(setGraph).catch(() => {});
    }, 250);
    return () => window.clearTimeout(t);
  }, [r?.code, r?.language, aois]); // eslint-disable-line react-hooks/exhaustive-deps

  const update = (i: number, patch: Partial<Routine>) =>
    onChange(routines.map((x, k) => (k === i ? { ...x, ...patch } : patch.is_main ? { ...x, is_main: false } : x)));
  const add = (language: Language) => {
    const base = { RLL: "Ladder", ST: "Calcul", FBD: "Blocs" }[language];
    let n = routines.length + 1;
    while (routines.some((x) => x.name === `${base}${n}`)) n++;
    onChange([...routines, { name: routines.length ? `${base}${n}` : (defaultMain ?? "MainRoutine"), language, description: "", code: "", is_main: routines.length === 0 }]);
    setIdx(routines.length);
  };
  async function remove() {
    if (!r || !(await confirm({ title: "Supprimer la routine ?", message: `« ${r.name} » sera retirée.`, danger: true, confirmLabel: "Supprimer" }))) return;
    const rest = routines.filter((_, k) => k !== idx);
    if (rest.length && !rest.some((x) => x.is_main)) rest[0] = { ...rest[0], is_main: true };
    onChange(rest);
    setIdx(0);
  }

  const addButtons = (cls = "btn") => (["RLL", "FBD", "ST"] as Language[]).map((l) => (
    <button key={l} className={cls} onClick={() => add(l)}><Plus size={13} /> {LANG_NAME[l]}</button>
  ));

  if (!r) {
    return (
      <div className="mx-auto mt-16 max-w-md text-center">
        <p className="font-medium">{emptyTitle ?? "Aucune logique pour l'instant"}</p>
        <p className="mt-1 text-[13px] text-muted">Demande à l'assistant, ou crée une routine à la main : ladder, FBD ou ST.</p>
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          {onAsk && <button className="btn btn-primary" onClick={() => onAsk("")}><Sparkles size={14} /> Générer par IA</button>}
          {addButtons()}
        </div>
      </div>
    );
  }
  const split = r.language !== "ST";
  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-panel px-4 py-2">
        <div className="flex gap-1 overflow-x-auto">
          {routines.map((x, i) => (
            <button key={i} onClick={() => setIdx(i)} className={`flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1 text-[13px] ${i === idx ? "bg-brand/15 text-ink" : "text-muted hover:bg-raised hover:text-ink"}`}>
              <span className="font-mono text-[10px] font-bold text-brand">{x.language}</span>{x.name}{x.is_main && <span title="Routine principale" className="text-brand">★</span>}
            </button>
          ))}
        </div>
        {addButtons("btn-ghost btn !py-1")}
        <div className="ml-auto flex items-center gap-2">
          {onAsk && <>
            <button className="btn btn-primary !py-1" onClick={() => onAsk("")} title="L'IA crée une nouvelle routine dans ce programme"><Sparkles size={13} /> Générer par IA</button>
            <button className="btn !py-1" onClick={() => onAsk(r.name)} title="L'IA réécrit cette routine">Réécrire « {r.name.length > 14 ? r.name.slice(0, 13) + "…" : r.name} »</button>
          </>}
          {simTags && <button className={`btn !py-1 ${sim ? "btn-primary" : ""}`} onClick={() => setSim((x) => !x)} title="Simuler le ladder : forcer des entrées et voir le courant circuler"><Zap size={13} /> Simuler</button>}
          <input className="input !w-44 !py-1" value={r.name} onChange={(e) => update(idx, { name: e.target.value })} aria-label="Nom de la routine" />
          <label className="flex items-center gap-1.5 text-xs text-muted"><input type="checkbox" checked={r.is_main} onChange={() => update(idx, { is_main: true })} /> Principale</label>
          <button className="icon-btn hover:!text-err" onClick={remove} aria-label="Supprimer la routine"><Trash2 size={15} /></button>
        </div>
      </div>
      {vendor !== "rockwell" && r.language !== "ST" && (
        <p className="border-b border-line bg-brand/5 px-4 py-1.5 text-xs text-muted">Pour ce fabricant, {r.language === "RLL" ? "le ladder" : "le FBD"} est converti en texte structuré à l'export{vendor === "schneider" && r.language === "FBD" ? " (ou exporté en FBD natif PLCopen si c'est la seule routine)" : ""}.</p>
      )}
      <div className={`grid min-h-0 flex-1 gap-3 p-4 ${split ? "lg:grid-cols-[minmax(320px,2fr)_3fr]" : ""}`}>
        <div className="min-h-[260px]">
          <CodeEditor value={r.code} language={r.language} onChange={(code) => update(idx, { code })} placeholder={PLACEHOLDER[r.language]} />
        </div>
        {sim && simTags ? (
          <div className="min-h-0 overflow-hidden rounded-xl border border-line bg-bg">
            <SimPanel tags={simTags} routines={routines} aois={aois} routine={r.name} />
          </div>
        ) : split && (
          <div className="min-h-0 overflow-auto rounded-xl border border-line bg-bg">
            <div className="sticky top-0 z-10 border-b border-line bg-panel/90 px-4 py-2 text-xs font-medium text-muted backdrop-blur">
              {r.language === "RLL" ? `Aperçu ladder · ${rungs.length} échelon${rungs.length > 1 ? "s" : ""}` : `Aperçu FBD · ${graph?.networks.length ?? 0} réseau${(graph?.networks.length ?? 0) > 1 ? "x" : ""}`}
            </div>
            {r.language === "RLL" ? <Ladder rungs={rungs} onEdit={(rs) => update(idx, { code: rs.map((x) => (x.comment ? x.comment.split("\n").map((l) => `// ${l}`).join("\n") + "\n" : "") + x.text).join("\n") })} /> : <Fbd graph={graph} />}
          </div>
        )}
      </div>
    </div>
  );
}
