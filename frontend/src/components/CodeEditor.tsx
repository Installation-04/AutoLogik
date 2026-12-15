import { useMemo, useRef } from "react";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const ST_KW = "IF|THEN|ELSE|ELSIF|END_IF|FOR|TO|BY|DO|END_FOR|WHILE|END_WHILE|REPEAT|UNTIL|END_REPEAT|CASE|OF|END_CASE|AND|OR|XOR|NOT|MOD|TRUE|FALSE|EXIT|RETURN";
const RE = {
  ST: new RegExp(`(\\/\\/[^\\n]*|\\(\\*[\\s\\S]*?\\*\\))|('(?:[^'$\\n]|\\$.)*')|\\b(${ST_KW})\\b|\\b(\\d+(?:\\.\\d+)?)\\b|(:=|[;,])`, "gi"),
  FBD: /(\/\/[^\n]*)|(?!)()|\b(TRUE|FALSE)\b|(\b\w+#[\w.:]+|\b\d+(?:\.\d+)?\b)|(:=|[(),;:])|\b([A-Za-z_]\w*)(?=\s*\()/gi,
  RLL: /(\/\/[^\n]*)|(?!)()|(?!)()|(\b\d+(?:\.\d+)?\b)|([[\],;?])|\b([A-Za-z_]\w*)(?=\()/g,
};

export function highlight(code: string, lang: "ST" | "RLL" | "FBD"): string {
  let out = "", last = 0;
  for (const m of code.matchAll(RE[lang])) {
    out += esc(code.slice(last, m.index));
    const [txt, c, s, k, n, p, i] = m as unknown as string[];
    const cls = c ? "c" : s ? "s" : k ? "k" : n ? "n" : p ? "p" : i ? "i" : "";
    out += cls ? `<span class="tok-${cls}">${esc(txt)}</span>` : esc(txt);
    last = (m.index ?? 0) + txt.length;
  }
  return out + esc(code.slice(last));
}

export default function CodeEditor({ value, onChange, language, placeholder }: {
  value: string; onChange: (v: string) => void; language: "ST" | "RLL" | "FBD"; placeholder?: string;
}) {
  const ta = useRef<HTMLTextAreaElement>(null);
  const pre = useRef<HTMLPreElement>(null);
  const gutter = useRef<HTMLDivElement>(null);
  const html = useMemo(() => highlight(value, language) + "\n", [value, language]);
  const count = Math.max(1, value.split("\n").length);

  const sync = () => {
    if (!ta.current) return;
    if (pre.current) { pre.current.scrollTop = ta.current.scrollTop; pre.current.scrollLeft = ta.current.scrollLeft; }
    if (gutter.current) gutter.current.scrollTop = ta.current.scrollTop;
  };
  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== "Tab") return;
    e.preventDefault();
    const el = e.currentTarget, { selectionStart: a, selectionEnd: b } = el;
    onChange(value.slice(0, a) + "  " + value.slice(b));
    requestAnimationFrame(() => { el.selectionStart = el.selectionEnd = a + 2; });
  };
  const shared = "font-mono text-[13px] leading-6 py-3 whitespace-pre";

  return (
    <div className="flex h-full min-h-[220px] overflow-hidden rounded-xl border border-line bg-bg focus-within:border-brand/60">
      <div ref={gutter} aria-hidden className={`${shared} w-11 shrink-0 select-none overflow-hidden border-r border-line bg-panel pr-2 text-right text-muted/70`}>
        {Array.from({ length: count }, (_, i) => <div key={i}>{i + 1}</div>)}
      </div>
      <div className="relative min-w-0 flex-1">
        <pre ref={pre} aria-hidden className={`${shared} pointer-events-none absolute inset-0 m-0 overflow-hidden px-3`} dangerouslySetInnerHTML={{ __html: html }} />
        <textarea
          ref={ta} value={value} onChange={(e) => onChange(e.target.value)} onScroll={sync} onKeyDown={onKey}
          spellCheck={false} wrap="off" placeholder={placeholder}
          className={`${shared} absolute inset-0 h-full w-full resize-none overflow-auto bg-transparent px-3 text-transparent caret-[rgb(var(--c-brand))] outline-none placeholder:text-muted/50`}
        />
      </div>
    </div>
  );
}
