import { useEffect, useState } from "react";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { api } from "../api";
import type { LadderRung, Program, Routine, Content } from "../types";
import CodeEditor from "../components/CodeEditor";
import Ladder from "../components/Ladder";
import { useConfirm } from "../components/ui";

const PLACEHOLDER = {
  RLL: "// Un échelon par instruction, terminée par ;\n// Une ligne // avant l'échelon sert de commentaire\n[XIC(Start),XIC(Motor_Run)]XIC(Stop)OTE(Motor_Run);",
  ST: "// Texte structuré (IEC 61131-3)\nIF Start AND NOT Stop THEN\n    Motor := TRUE;\nEND_IF;",
};

export default function LogicTab({ program, onChange, onAsk }: { program: Program; onChange: (c: Content) => void; onAsk: () => void }) {
  const confirm = useConfirm();
  const { routines } = program.content;
  const [idx, setIdx] = useState(0);
  const [rungs, setRungs] = useState<LadderRung[]>([]);
  const r: Routine | undefined = routines[Math.min(idx, routines.length - 1)];
  const canRLL = program.vendor === "rockwell";

  useEffect(() => { if (idx >= routines.length && routines.length) setIdx(routines.length - 1); }, [routines.length, idx]);
  useEffect(() => {
    if (!r || r.language !== "RLL") { setRungs([]); return; }
    const t = window.setTimeout(() => {
      api.post<{ rungs: LadderRung[] }>("/api/ladder", { code: r.code }).then((x) => setRungs(x.rungs)).catch(() => {});
    }, 250);
    return () => window.clearTimeout(t);
  }, [r?.code, r?.language]); // eslint-disable-line react-hooks/exhaustive-deps

  const update = (i: number, patch: Partial<Routine>) =>
    onChange({ ...program.content, routines: routines.map((x, k) => (k === i ? { ...x, ...patch } : patch.is_main ? { ...x, is_main: false } : x)) });
  const add = (language: "ST" | "RLL") => {
    const base = language === "RLL" ? "Routine" : "Calcul";
    let n = routines.length + 1;
    while (routines.some((x) => x.name === `${base}${n}`)) n++;
    onChange({ ...program.content, routines: [...routines, { name: routines.length ? `${base}${n}` : "MainRoutine", language, description: "", code: "", is_main: routines.length === 0 }] });
    setIdx(routines.length);
  };
  async function remove() {
    if (!r || !(await confirm({ title: "Supprimer la routine ?", message: `« ${r.name} » sera retirée du programme.`, danger: true, confirmLabel: "Supprimer" }))) return;
    const rest = routines.filter((_, k) => k !== idx);
    if (rest.length && !rest.some((x) => x.is_main)) rest[0] = { ...rest[0], is_main: true };
    onChange({ ...program.content, routines: rest });
    setIdx(0);
  }

  if (!r) {
    return (
      <div className="mx-auto mt-20 max-w-md text-center">
        <p className="font-medium">Ce programme n'a pas encore de logique</p>
        <p className="mt-1 text-[13px] text-muted">Demande à l'assistant de la générer, ou crée une routine à la main.</p>
        <div className="mt-4 flex justify-center gap-2">
          <button className="btn btn-primary" onClick={onAsk}><Sparkles size={14} /> Demander à l'IA</button>
          {canRLL && <button className="btn" onClick={() => add("RLL")}><Plus size={14} /> Routine ladder</button>}
          <button className="btn" onClick={() => add("ST")}><Plus size={14} /> Routine ST</button>
        </div>
      </div>
    );
  }

  const split = r.language === "RLL";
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
        {canRLL && <button className="btn-ghost btn !py-1" onClick={() => add("RLL")}><Plus size={13} /> Ladder</button>}
        <button className="btn-ghost btn !py-1" onClick={() => add("ST")}><Plus size={13} /> ST</button>
        <div className="ml-auto flex items-center gap-2">
          <input className="input !w-44 !py-1" value={r.name} onChange={(e) => update(idx, { name: e.target.value })} aria-label="Nom de la routine" />
          <label className="flex items-center gap-1.5 text-xs text-muted"><input type="checkbox" checked={r.is_main} onChange={() => update(idx, { is_main: true })} /> Principale</label>
          <button className="icon-btn hover:!text-err" onClick={remove} aria-label="Supprimer la routine"><Trash2 size={15} /></button>
        </div>
      </div>
      <div className={`grid min-h-0 flex-1 gap-3 p-4 ${split ? "lg:grid-cols-[minmax(320px,2fr)_3fr]" : ""}`}>
        <div className="min-h-[260px]">
          <CodeEditor value={r.code} language={r.language} onChange={(code) => update(idx, { code })} placeholder={PLACEHOLDER[r.language]} />
        </div>
        {split && (
          <div className="min-h-0 overflow-auto rounded-xl border border-line bg-bg">
            <div className="sticky top-0 z-10 border-b border-line bg-panel/90 px-4 py-2 text-xs font-medium text-muted backdrop-blur">Aperçu ladder · {rungs.length} échelon{rungs.length > 1 ? "s" : ""}</div>
            <Ladder rungs={rungs} />
          </div>
        )}
      </div>
    </div>
  );
}
