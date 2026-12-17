import { useState } from "react";
import { ArrowDown, ArrowUp, Check, Pencil, Plus, Trash2, X } from "lucide-react";
import type { LadderNode, LadderRung } from "../types";

export interface RungEdit { comment: string; text: string }

const PARAMS: Record<string, string[]> = {
  TON: ["Timer", "Preset", "Accum"], TOF: ["Timer", "Preset", "Accum"], RTO: ["Timer", "Preset", "Accum"],
  CTU: ["Counter", "Preset", "Accum"], CTD: ["Counter", "Preset", "Accum"], RES: ["Structure"],
  MOV: ["Source", "Dest"], CLR: ["Dest"], NEG: ["Source", "Dest"], ABS: ["Source", "Dest"], SQR: ["Source", "Dest"],
  ADD: ["Source A", "Source B", "Dest"], SUB: ["Source A", "Source B", "Dest"], MUL: ["Source A", "Source B", "Dest"],
  DIV: ["Source A", "Source B", "Dest"], MOD: ["Source A", "Source B", "Dest"], CPT: ["Dest", "Expression"],
  EQU: ["Source A", "Source B"], NEQ: ["Source A", "Source B"], LES: ["Source A", "Source B"],
  LEQ: ["Source A", "Source B"], GRT: ["Source A", "Source B"], GEQ: ["Source A", "Source B"], LIM: ["Low", "Test", "High"],
  JSR: ["Routine"], COP: ["Source", "Dest", "Length"], FLL: ["Source", "Dest", "Length"],
};
const CH = 7.2; // largeur moyenne d'un caractère à 12 px

interface Box { w: number; h: number; y0: number; draw: (x: number, y: number) => React.ReactNode }
const clip = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

function inst(n: Extract<LadderNode, { type: "inst" }>): Box {
  const { name, args, kind } = n;
  if (kind === "contact" || kind === "contact_nc") {
    const w = Math.max(96, clip(args[0] ?? "", 22).length * CH + 24);
    return { w, h: 66, y0: 36, draw: (x, y) => (
      <g>
        <line x1={x} y1={y + 36} x2={x + w / 2 - 7} y2={y + 36} className="lw" />
        <line x1={x + w / 2 + 7} y1={y + 36} x2={x + w} y2={y + 36} className="lw" />
        <line x1={x + w / 2 - 7} y1={y + 22} x2={x + w / 2 - 7} y2={y + 50} className="ls" />
        <line x1={x + w / 2 + 7} y1={y + 22} x2={x + w / 2 + 7} y2={y + 50} className="ls" />
        {kind === "contact_nc" && <line x1={x + w / 2 - 12} y1={y + 52} x2={x + w / 2 + 12} y2={y + 20} className="ls" />}
        <text x={x + w / 2} y={y + 14} textAnchor="middle" className="lt">{clip(args[0] ?? "", 22)}</text>
        <text x={x + w / 2} y={y + 64} textAnchor="middle" className="lm">{name}</text>
      </g>) };
  }
  if (kind === "coil" || kind === "coil_l" || kind === "coil_u") {
    const w = Math.max(96, clip(args[0] ?? "", 22).length * CH + 24);
    const tag = kind === "coil_l" ? "L" : kind === "coil_u" ? "U" : "";
    return { w, h: 66, y0: 36, draw: (x, y) => (
      <g>
        <line x1={x} y1={y + 36} x2={x + w / 2 - 12} y2={y + 36} className="lw" />
        <line x1={x + w / 2 + 12} y1={y + 36} x2={x + w} y2={y + 36} className="lw" />
        <path d={`M ${x + w / 2 - 6} ${y + 22} Q ${x + w / 2 - 15} ${y + 36} ${x + w / 2 - 6} ${y + 50}`} className="ls" fill="none" />
        <path d={`M ${x + w / 2 + 6} ${y + 22} Q ${x + w / 2 + 15} ${y + 36} ${x + w / 2 + 6} ${y + 50}`} className="ls" fill="none" />
        {tag && <text x={x + w / 2} y={y + 41} textAnchor="middle" className="lt" fontWeight={700}>{tag}</text>}
        <text x={x + w / 2} y={y + 14} textAnchor="middle" className="lt">{clip(args[0] ?? "", 22)}</text>
        <text x={x + w / 2} y={y + 64} textAnchor="middle" className="lm">{name}</text>
      </g>) };
  }
  // bloc (temporisateurs, compteurs, calculs, comparaisons…)
  const labels = PARAMS[name.toUpperCase()] ?? [];
  const rows = args.length ? args : [];
  const labelW = Math.max(0, ...rows.map((_, i) => (labels[i] ?? `Arg ${i + 1}`).length)) * CH;
  const valW = Math.max(0, ...rows.map((a) => clip(a, 26).length)) * CH;
  const w = Math.max(150, Math.min(340, labelW + valW + 40));
  const h = 30 + rows.length * 18 + 8;
  return { w, h, y0: 15, draw: (x, y) => (
    <g>
      <line x1={x} y1={y + 15} x2={x + 6} y2={y + 15} className="lw" />
      <line x1={x + w - 6} y1={y + 15} x2={x + w} y2={y + 15} className="lw" />
      <rect x={x + 6} y={y} width={w - 12} height={h} rx={6} className="lb" />
      <rect x={x + 6} y={y} width={w - 12} height={30} rx={6} className="lh" />
      <text x={x + w / 2} y={y + 20} textAnchor="middle" className="lt" fontWeight={700}>{name}</text>
      {rows.map((a, i) => (
        <g key={i}>
          <text x={x + 16} y={y + 46 + i * 18} className="lm">{labels[i] ?? `Arg ${i + 1}`}</text>
          <text x={x + w - 16} y={y + 46 + i * 18} textAnchor="end" className="lt">{clip(a, 26)}</text>
        </g>
      ))}
    </g>) };
}

function seq(n: Extract<LadderNode, { type: "seq" }>): Box {
  if (!n.items.length) return { w: 0, h: 24, y0: 12, draw: () => null };
  const boxes = n.items.map(layout);
  const y0 = Math.max(...boxes.map((b) => b.y0));
  const h = Math.max(...boxes.map((b) => y0 - b.y0 + b.h));
  const w = boxes.reduce((s, b) => s + b.w, 0);
  return { w, h, y0, draw: (x, y) => {
    let cx = x;
    return boxes.map((b, i) => { const el = <g key={i}>{b.draw(cx, y + y0 - b.y0)}</g>; cx += b.w; return el; });
  } };
}

function branch(n: Extract<LadderNode, { type: "branch" }>): Box {
  const boxes = n.paths.map(layout);
  const inner = Math.max(40, ...boxes.map((b) => b.w));
  const w = inner + 32, gap = 8;
  const offs: number[] = [];
  let acc = 0;
  boxes.forEach((b) => { offs.push(acc); acc += b.h + gap; });
  const h = acc - gap, y0 = boxes[0].y0;
  return { w, h, y0, draw: (x, y) => {
    const ys = boxes.map((b, i) => y + offs[i] + b.y0);
    return (
      <g>
        <line x1={x} y1={ys[0]} x2={x} y2={ys[ys.length - 1]} className="lw" />
        <line x1={x + w} y1={ys[0]} x2={x + w} y2={ys[ys.length - 1]} className="lw" />
        {boxes.map((b, i) => (
          <g key={i}>
            <line x1={x} y1={ys[i]} x2={x + 16} y2={ys[i]} className="lw" />
            {b.draw(x + 16, y + offs[i])}
            <line x1={x + 16 + b.w} y1={ys[i]} x2={x + w} y2={ys[i]} className="lw" />
          </g>
        ))}
      </g>
    );
  } };
}

function layout(n: LadderNode): Box {
  const b = n.type === "inst" ? inst(n) : n.type === "seq" ? seq(n) : branch(n);
  if (n.pin === undefined) return b;
  const cls = n.pout ? "on" : n.pin ? "inp" : "";
  const info = n.type === "inst" ? n.info : undefined;
  return { ...b, draw: (x, y) => (
    <g className={cls}>
      {b.draw(x, y)}
      {info && <text x={x + b.w / 2} y={y + b.h + 11} textAnchor="middle" className="lm">{info.join("  ")}</text>}
    </g>) };
}

function hasInfo(n: LadderNode): boolean {
  return n.type === "inst" ? !!n.info : n.type === "seq" ? n.items.some(hasInfo) : n.paths.some(hasInfo);
}

export default function Ladder({ rungs, onEdit }: { rungs: LadderRung[]; onEdit?: (r: RungEdit[]) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const [draft, setDraft] = useState<RungEdit>({ comment: "", text: "" });
  const plain: RungEdit[] = rungs.map((r) => ({ comment: r.comment, text: r.text }));
  const commit = (next: RungEdit[]) => onEdit?.(next);
  const move = (i: number, d: number) => { const n = [...plain]; [n[i], n[i + d]] = [n[i + d], n[i]]; commit(n); };
  const startEdit = (i: number) => { setDraft(plain[i] ?? { comment: "", text: "" }); setEditing(i); };
  const save = () => {
    if (editing === null) return;
    const t = draft.text.trim();
    const d = { comment: draft.comment.trim(), text: t && !t.endsWith(";") ? t + ";" : t };
    const n = [...plain];
    if (editing >= n.length) n.push(d); else n[editing] = d;
    commit(n.filter((x) => x.text));
    setEditing(null);
  };
  const laid = rungs.map((r) => (r.tree ? layout(r.tree) : null));
  const maxW = Math.max(300, ...laid.map((b) => (b ? b.w : 0))) + 24;
  return (
    <div className="ladder space-y-3 p-4">
      <style>{`.ladder .lw{stroke:rgb(var(--c-muted));stroke-width:1.6}.ladder .ls{stroke:rgb(var(--c-ink));stroke-width:2.2}
      .ladder .lt{fill:rgb(var(--c-ink));font:12px ui-monospace,Consolas,monospace}.ladder .lm{fill:rgb(var(--c-muted));font:10.5px ui-monospace,Consolas,monospace}
      .ladder .lb{fill:rgb(var(--c-panel));stroke:rgb(var(--c-ink) / .7);stroke-width:1.4}.ladder .lh{fill:rgb(var(--c-brand) / .16);stroke:none}
      .ladder .on .lw{stroke:rgb(34 197 94)}.ladder .on .ls{stroke:rgb(34 197 94)}.ladder .inp>.lw:first-of-type,.ladder .inp line.lw:first-of-type{stroke:rgb(34 197 94)}
      .ladder .rail{stroke:rgb(var(--c-brand));stroke-width:3}`}</style>
      {rungs.length === 0 && <p className="py-12 text-center text-sm text-muted">Aucun échelon. Écris du ladder à gauche (ex. <code className="font-mono">XIC(Start)OTE(Motor);</code>) ou demande à l'assistant.</p>}
      {rungs.map((r, i) => {
        const b = laid[i];
        const H = b ? b.h + 12 + (r.tree && hasInfo(r.tree) ? 14 : 0) : 0;
        return (
          <div key={i} className="card overflow-x-auto">
            <div className="flex items-baseline gap-3 border-b border-line px-4 py-2">
              <span className="rounded bg-brand/15 px-1.5 py-0.5 font-mono text-xs font-bold text-brand">{r.number}</span>
              <span className="truncate text-[13px] text-muted">{r.comment || "—"}</span>
              {onEdit && editing !== i && (
                <span className="ml-auto flex shrink-0 gap-0.5">
                  <button className="icon-btn !p-1" disabled={i === 0} onClick={() => move(i, -1)} title="Monter l'échelon" aria-label="Monter l'échelon"><ArrowUp size={13} /></button>
                  <button className="icon-btn !p-1" disabled={i === rungs.length - 1} onClick={() => move(i, 1)} title="Descendre l'échelon" aria-label="Descendre l'échelon"><ArrowDown size={13} /></button>
                  <button className="icon-btn !p-1" onClick={() => startEdit(i)} title="Modifier l'échelon" aria-label="Modifier l'échelon"><Pencil size={13} /></button>
                  <button className="icon-btn !p-1 hover:!text-err" onClick={() => commit(plain.filter((_, k) => k !== i))} title="Supprimer l'échelon" aria-label="Supprimer l'échelon"><Trash2 size={13} /></button>
                </span>
              )}
            </div>
            {onEdit && editing === i && <RungForm draft={draft} setDraft={setDraft} onSave={save} onCancel={() => setEditing(null)} />}
            {r.error || !b ? (
              <p className="px-4 py-3 font-mono text-[12px] text-err">⚠ {r.error ?? "Échelon illisible"}<br /><span className="text-muted">{r.text}</span></p>
            ) : (
              <svg width={maxW + 28} height={H} role="img" aria-label={`Échelon ${r.number}`}>
                <line x1={6} y1={0} x2={6} y2={H} className="rail" />
                <line x1={maxW + 22} y1={0} x2={maxW + 22} y2={H} className="rail" />
                <line x1={6} y1={6 + b.y0} x2={16} y2={6 + b.y0} className="lw" />
                {b.draw(16, 6)}
                <line x1={16 + b.w} y1={6 + b.y0} x2={maxW + 22} y2={6 + b.y0} className="lw" />
              </svg>
            )}
          </div>
        );
      })}
      {onEdit && (editing === rungs.length
        ? <div className="card"><RungForm draft={draft} setDraft={setDraft} onSave={save} onCancel={() => setEditing(null)} /></div>
        : <button className="btn w-full justify-center" onClick={() => startEdit(rungs.length)}><Plus size={14} /> Ajouter un échelon</button>)}
    </div>
  );
}

function RungForm({ draft, setDraft, onSave, onCancel }: { draft: RungEdit; setDraft: (d: RungEdit) => void; onSave: () => void; onCancel: () => void }) {
  return (
    <div className="space-y-2 border-b border-line p-3">
      <input className="input !py-1 text-[12.5px]" placeholder="Commentaire (facultatif)" value={draft.comment} onChange={(e) => setDraft({ ...draft, comment: e.target.value })} />
      <textarea className="input min-h-[64px] font-mono text-[12.5px]" autoFocus spellCheck={false} placeholder="[XIC(Start),XIC(Run)]XIO(Stop)OTE(Run);" value={draft.text} onChange={(e) => setDraft({ ...draft, text: e.target.value })}
        onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); onSave(); } if (e.key === "Escape") onCancel(); }} />
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn btn-primary !py-1" onClick={onSave}><Check size={13} /> Enregistrer</button>
        <button className="btn !py-1" onClick={onCancel}><X size={13} /> Annuler</button>
        <span className="text-[11px] text-muted">Ctrl+Entrée pour enregistrer.</span>
      </div>
    </div>
  );
}
