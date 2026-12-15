import type { FbdGraph, FbdNode } from "../types";

const CELL = 118, COLW = 210, PAD = 20, BW = 132, RW = 136;
const pinY = (i: number) => 40 + i * 20;
const height = (n: FbdNode) => (n.kind === "block" ? 40 + Math.max(n.ins!.length, n.outs!.length) * 20 : 28);

function layout(n: FbdNode, rowBase: number) {
  const x = PAD + n.col * COLW, y = PAD + (n.row - rowBase) * CELL;
  return { x, y, w: n.kind === "block" ? BW : RW, h: height(n) };
}

export default function Fbd({ graph }: { graph: FbdGraph | null }) {
  if (!graph) return null;
  const empty = graph.networks.length === 0;
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  return (
    <div className="fbd space-y-3 p-4">
      <style>{`.fbd .w{stroke:rgb(var(--c-muted));stroke-width:1.6;fill:none}.fbd .t{fill:rgb(var(--c-ink));font:12px ui-monospace,Consolas,monospace}
      .fbd .m{fill:rgb(var(--c-muted));font:10.5px ui-monospace,Consolas,monospace}.fbd .b{fill:rgb(var(--c-panel));stroke:rgb(var(--c-ink) / .7);stroke-width:1.4}
      .fbd .h{fill:rgb(var(--c-brand) / .16)}.fbd .r{fill:rgb(var(--c-raised));stroke:rgb(var(--c-line));stroke-width:1.2}.fbd .l{fill:rgb(var(--c-ok) / .12);stroke:rgb(var(--c-ok) / .6)}
      .fbd .o{fill:rgb(var(--c-brand) / .12);stroke:rgb(var(--c-brand) / .7)}`}</style>
      {empty && <p className="py-12 text-center text-sm text-muted">Aucun réseau. Écris par ex. <code className="font-mono">Motor := AND(Start, NOT(Stop));</code> ou demande à l'assistant.</p>}
      {graph.networks.map((net) => {
        const nodes = graph.nodes.filter((n) => n.net === net.number);
        const edges = graph.edges.filter((e) => byId.get(e.to)?.net === net.number);
        const boxes = new Map(nodes.map((n) => [n.id, layout(n, net.row)]));
        const off = edges.some((e) => !boxes.has(e.from)) ? 120 : 0;
        const W = Math.max(300, ...[...boxes.values()].map((b) => b.x + b.w)) + PAD + off;
        const H = Math.max(70, ...[...boxes.values()].map((b) => b.y + b.h)) + PAD;
        return (
          <div key={net.number} className="card overflow-x-auto">
            <div className="flex items-baseline gap-3 border-b border-line px-4 py-2">
              <span className="rounded bg-brand/15 px-1.5 py-0.5 font-mono text-xs font-bold text-brand">{net.number}</span>
              <span className="truncate text-[13px] text-muted">{net.comment || "—"}</span>
            </div>
            {net.error ? (
              <p className="px-4 py-3 font-mono text-[12px] text-err">⚠ {net.error}<br /><span className="text-muted">{net.text}</span></p>
            ) : (
              <svg width={W} height={H} role="img" aria-label={`Réseau ${net.number}`}><g transform={`translate(${off} 0)`}>
                {edges.map((e, i) => {
                  const s = byId.get(e.from)!, d = byId.get(e.to)!;
                  const sb = boxes.get(e.from), db = boxes.get(e.to)!;
                  if (!sb) { // source dans un autre réseau : renvoi par étiquette
                    const dy = d.kind === "block" ? db.y + pinY(Math.max(0, d.ins!.indexOf(e.to_pin))) - 4 : db.y + db.h / 2;
                    const lbl = `${s.inst || s.label}${e.from_pin ? "." + e.from_pin : ""}`;
                    return (
                      <g key={i}>
                        <path className="w" d={`M${db.x - 6} ${dy} H${db.x}`} />
                        <text x={db.x - 10} y={dy + 4} textAnchor="end" className="m">{lbl} ▸</text>
                      </g>
                    );
                  }
                  const sy = s.kind === "block" ? sb.y + pinY(Math.max(0, s.outs!.indexOf(e.from_pin ?? s.outs![0]))) - 4 : sb.y + sb.h / 2;
                  const dy = d.kind === "block" ? db.y + pinY(Math.max(0, d.ins!.indexOf(e.to_pin))) - 4 : db.y + db.h / 2;
                  const x1 = sb.x + sb.w, x2 = db.x, xm = x2 - 22;
                  return <path key={i} className="w" d={`M${x1} ${sy} H${Math.max(xm, x1 + 8)} V${dy} H${x2}`} />;
                })}
                {nodes.map((n) => {
                  const b = boxes.get(n.id)!;
                  if (n.kind !== "block") {
                    const isOut = n.kind === "out";
                    return (
                      <g key={n.id}>
                        <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={14} className={n.literal ? "r" : isOut ? "o" : "l"} />
                        <text x={b.x + b.w / 2} y={b.y + 18} textAnchor="middle" className="t">{n.label!.length > 19 ? n.label!.slice(0, 18) + "…" : n.label}</text>
                      </g>
                    );
                  }
                  return (
                    <g key={n.id}>
                      <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={6} className="b" />
                      <path d={`M${b.x} ${b.y + 26}V${b.y + 6}a6 6 0 0 1 6 -6H${b.x + b.w - 6}a6 6 0 0 1 6 6V${b.y + 26}Z`} className="h" />
                      <text x={b.x + b.w / 2} y={b.y + 17} textAnchor="middle" className="t" fontWeight={700}>{n.type}</text>
                      {n.inst && <text x={b.x + b.w / 2} y={b.y - 5} textAnchor="middle" className="m">{n.inst}</text>}
                      {n.ins!.map((p, i) => <text key={p} x={b.x + 8} y={b.y + pinY(i)} className="m">{p}</text>)}
                      {n.outs!.map((p, i) => <text key={p} x={b.x + b.w - 8} y={b.y + pinY(i)} textAnchor="end" className="m">{p}</text>)}
                    </g>
                  );
                })}
              </g></svg>
            )}
          </div>
        );
      })}
    </div>
  );
}
