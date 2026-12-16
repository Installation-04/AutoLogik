import { Fragment } from "react";

/** Rendu Markdown minimal (titres, listes, gras, code) sans HTML brut : le texte de l'IA n'est jamais interprété comme HTML. */
function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((p, i) =>
    p.startsWith("**") && p.endsWith("**") && p.length > 4 ? <strong key={i}>{p.slice(2, -2)}</strong>
      : p.startsWith("`") && p.endsWith("`") && p.length > 2 ? <code key={i} className="rounded bg-raised px-1 font-mono text-[12px]">{p.slice(1, -1)}</code>
      : <Fragment key={i}>{p}</Fragment>);
}

export default function Markdown({ text }: { text: string }) {
  const out: React.ReactNode[] = [];
  let list: string[] = [];
  const flush = () => { if (list.length) { out.push(<ul key={out.length} className="my-1.5 list-disc space-y-1 pl-5">{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = []; } };
  for (const raw of text.split("\n")) {
    const line = raw.trimEnd();
    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    const li = /^\s*[-*•]\s+(.*)$/.exec(line) ?? /^\s*\d+[.)]\s+(.*)$/.exec(line);
    if (li) { list.push(li[1]); continue; }
    flush();
    if (h) out.push(<h4 key={out.length} className="mb-1 mt-4 text-[13.5px] font-semibold first:mt-0">{inline(h[2])}</h4>);
    else if (line.trim()) out.push(<p key={out.length} className="my-1.5">{inline(line)}</p>);
  }
  flush();
  return <div className="text-[13.5px] leading-relaxed">{out}</div>;
}
