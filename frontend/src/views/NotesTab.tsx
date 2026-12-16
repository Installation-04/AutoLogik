import { useRef, useState } from "react";
import { Check, FileUp, Sparkles } from "lucide-react";
import { api } from "../api";
import type { Content, ExtractedDoc, Program, QuoteAnalysis } from "../types";
import Markdown from "../components/Markdown";
import { Spinner, useToast } from "../components/ui";

export default function NotesTab({ program, onPatch, onChange }: { program: Program; onPatch: (c: Partial<Program>) => void; onChange: (c: Content) => void }) {
  const toast = useToast();
  const file = useRef<HTMLInputElement>(null);
  const [upBusy, setUpBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [quote, setQuote] = useState<QuoteAnalysis | null>(null);

  async function upload(f: File) {
    setUpBusy(true);
    try {
      const d = await api.upload<ExtractedDoc>("/api/documents/extract", f);
      const block = `\n\n===== Document : ${d.name}${d.pages ? ` (${d.pages} p.)` : ""} =====\n${d.text}`;
      onPatch({ spec: (program.spec + block).trimStart() });
      toast("ok", `${d.name} ajouté au cahier des charges (${d.chars.toLocaleString("fr-CA")} caractères${d.truncated ? ", tronqué" : ""}).`);
    } catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
    finally { setUpBusy(false); if (file.current) file.current.value = ""; }
  }

  async function analyze() {
    setAiBusy(true); setQuote(null);
    try { setQuote(await api.post<QuoteAnalysis>(`/api/programs/${program.id}/quote/analyze`, { text: program.spec })); }
    catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
    finally { setAiBusy(false); }
  }

  function addTags() {
    if (!quote) return;
    const have = new Set(program.content.tags.map((t) => t.name.toLowerCase()));
    const fresh = quote.tags.filter((t) => !have.has(t.name.toLowerCase()));
    onChange({ ...program.content, tags: [...program.content.tags, ...fresh] });
    toast("ok", `${fresh.length} tag(s) ajouté(s)${quote.tags.length - fresh.length ? ` (${quote.tags.length - fresh.length} déjà présents)` : ""}.`);
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4 p-6">
      <div><label className="label">Description</label><input className="input" value={program.description} onChange={(e) => onPatch({ description: e.target.value })} placeholder="Une ligne de description (visible dans l'arborescence)" /></div>
      <div>
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <label className="label !mb-0">Cahier des charges / devis / notes (envoyé à l'IA comme contexte)</label>
          <input ref={file} type="file" hidden accept=".pdf,.docx,.xlsx,.txt,.md,.csv,.tsv,.json" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
          <button className="btn ml-auto" onClick={() => file.current?.click()} disabled={upBusy}>{upBusy ? <Spinner /> : <FileUp size={14} />} Téléverser un devis / document</button>
        </div>
        <textarea className="input min-h-[320px] resize-y leading-relaxed" value={program.spec} onChange={(e) => onPatch({ spec: e.target.value })}
          placeholder={"Ex. : Convoyeur C3, moteur 480 V.\n- Démarrage par PB_Start, arrêt par PB_Stop (NF)\n- Arrêt d'urgence câblé en série, lu à l'entrée I0.2\n- Délai de 3 s avant démarrage, voyant vert en marche\n\nOu téléverse un devis (PDF avec texte, DOCX, XLSX, TXT, CSV) : le texte est extrait ici, rien d'autre n'est conservé."} />
        <p className="mt-1 text-xs text-muted">Formats : PDF (avec texte, pas de numérisation), DOCX, XLSX, TXT/MD/CSV — 15 Mo max. Le texte est ajouté ici, tu peux le nettoyer (retirer les prix, etc.) avant de l'envoyer à l'IA.</p>
      </div>

      <div className="card space-y-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-[13px] font-semibold">Analyse du devis par IA</h3>
          <button className="btn btn-primary ml-auto" onClick={analyze} disabled={aiBusy || !program.spec.trim()}>{aiBusy ? <Spinner /> : <Sparkles size={14} />} Analyser le cahier des charges</button>
        </div>
        <p className="text-xs text-muted">Résumé de l'étendue, estimation des E/S, séquence, questions à clarifier avec le client et tags proposés. Le texte ci-dessus est envoyé au fournisseur d'IA configuré.</p>
        {quote && (
          <div className="space-y-3 border-t border-line pt-3">
            <Markdown text={quote.summary} />
            {quote.questions.length > 0 && <div><h4 className="mb-1 text-[13px] font-semibold">À clarifier avec le client</h4><ul className="list-disc space-y-1 pl-5 text-[13px]">{quote.questions.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
            {quote.tags.length > 0 && (
              <div>
                <h4 className="mb-1 text-[13px] font-semibold">Tags proposés ({quote.tags.length})</h4>
                <div className="max-h-48 overflow-auto rounded-lg border border-line"><table className="w-full text-left text-xs"><tbody className="divide-y divide-line">
                  {quote.tags.map((t) => <tr key={t.name}><td className="px-2.5 py-1 font-mono">{t.name}</td><td className="px-2.5 py-1 font-mono">{t.data_type}</td><td className="px-2.5 py-1 text-muted">{t.description}</td></tr>)}
                </tbody></table></div>
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              {quote.tags.length > 0 && <button className="btn btn-primary" onClick={addTags}><Check size={14} /> Ajouter les tags au programme</button>}
              <button className="btn" onClick={() => { onPatch({ spec: `${program.spec.trimEnd()}\n\n===== Résumé (IA) =====\n${quote.summary}` }); toast("ok", "Résumé ajouté au cahier des charges."); }}>Ajouter le résumé aux notes</button>
            </div>
            <p className="text-[11.5px] text-muted">Basé uniquement sur le document : l'IA peut mal interpréter. Valide les quantités et les tags avec le client.</p>
          </div>
        )}
      </div>
    </div>
  );
}
