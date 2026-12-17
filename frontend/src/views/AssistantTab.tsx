import { useEffect, useRef, useState } from "react";
import { Bot, Check, Cpu, Send, Sparkles, AlertTriangle, User, X, Paperclip, Wand2 } from "lucide-react";
import { api } from "../api";
import type { ChatMsg, Content, ExtractedDoc, Issue, Program, Settings } from "../types";
import { Spinner, useToast } from "../components/ui";

const SUGGESTIONS: Record<string, string[]> = {
  rockwell: ["Démarrage/arrêt moteur avec auto-maintien, arrêt NF et voyant de marche", "Délai de 5 s avant démarrage du convoyeur avec avertisseur sonore", "Régulation de niveau d'un réservoir avec hystérésis et défaut capteur", "Crée une AOI Pump_Ctrl (commande, défaut mémorisé, sortie) et appelle-la en FBD"],
  siemens: ["Commande de convoyeur en SCL avec délai de redémarrage et arrêt d'urgence", "Machine à états simple : arrêt, marche, défaut avec acquittement", "Mise à l'échelle d'une entrée analogique 4-20 mA en SCL"],
  schneider: ["Commande de pompe marche/arrêt avec relais thermique et défaut", "Séquence de 3 vérins avec fins de course et temporisation de sécurité", "Mise à l'échelle d'une entrée analogique avec détection de câble coupé"],
};

type Scope = "program" | "routine" | "aoi";
const SCOPES: { id: Scope; label: string }[] = [{ id: "program", label: "Programme complet" }, { id: "routine", label: "Routine" }, { id: "aoi", label: "AOI" }];

export default function AssistantTab({ program, onPatch, onApply, onOpenSettings, preset }: {
  program: Program; onPatch: (c: Partial<Program>) => void; onApply: (c: Content) => void; onOpenSettings: () => void; preset?: { scope: "routine" | "aoi"; target: string; n: number } | null;
}) {
  const toast = useToast();
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [secs, setSecs] = useState(0);
  const [cfg, setCfg] = useState<Settings | null>(null);
  const [scope, setScope] = useState<Scope>("program");
  const [target, setTarget] = useState("");
  const [docs, setDocs] = useState<{ name: string; text: string }[]>([]);
  const [structured, setStructured] = useState(false);
  const [questions, setQuestions] = useState<string[]>([]);
  const fileIn = useRef<HTMLInputElement>(null);
  useEffect(() => { if (preset) { setScope(preset.scope); setTarget(preset.target); } }, [preset]);
  const end = useRef<HTMLDivElement>(null);
  const chat = program.chat;

  useEffect(() => { api.get<{ settings: Settings }>("/api/settings").then((r) => setCfg(r.settings)).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [chat.length, busy]);
  useEffect(() => {
    if (!busy) return;
    setSecs(0);
    const t = setInterval(() => setSecs((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [busy]);

  const configured = !!cfg?.ai_model;
  const local = cfg?.ai_provider === "ollama" || cfg?.ai_provider === "custom";

  async function attach(files: FileList | null) {
    if (!files) return;
    for (const f of Array.from(files)) {
      try { const d = await api.upload<ExtractedDoc>("/api/documents/extract", f); setDocs((x) => [...x, { name: d.name, text: d.text }]); setStructured(false); }
      catch (e) { toast("err", `${f.name} : ${e instanceof Error ? e.message : String(e)}`); }
    }
    if (fileIn.current) fileIn.current.value = "";
  }

  /** Met la demande en forme (sections claires) à partir du texte, des documents joints et du programme. Sans appel à l'IA. */
  async function structure(text: string) {
    const r = await api.post<{ brief: string; questions: string[] }>(`/api/programs/${program.id}/brief`, { prompt: text, scope, target: scope === "program" ? "" : target, content: program.content, spec: program.spec, attachments: docs });
    setQuestions(r.questions);
    return r.brief;
  }

  async function doStructure() {
    if (!input.trim() && docs.length === 0) return;
    try { setInput(await structure(input)); setStructured(true); setDocs([]); }
    catch (e) { toast("err", e instanceof Error ? e.message : String(e)); }
  }

  async function send(text: string) {
    text = text.trim();
    if (!text || busy) return;
    if (docs.length) { try { text = await structure(text); setDocs([]); } catch (e) { toast("err", e instanceof Error ? e.message : String(e)); return; } }
    setStructured(false);
    const withUser: ChatMsg[] = [...chat, { role: "user", content: text }];
    onPatch({ chat: withUser });
    setInput("");
    setBusy(true);
    try {
      const r = await api.post<{ message: string; program: Content; issues: Issue[]; repaired: boolean }>(
        `/api/programs/${program.id}/generate`, { prompt: text, content: program.content, spec: program.spec, scope, target: scope === "program" ? "" : target });
      onPatch({ chat: [...withUser, { role: "assistant", content: r.message || "Voici une proposition.", proposal: { program: r.program, issues: r.issues, repaired: r.repaired } }] });
    } catch (e) {
      onPatch({ chat: [...withUser, { role: "assistant", content: e instanceof Error ? e.message : String(e), error: true }] });
    } finally { setBusy(false); }
  }

  function apply(i: number) {
    const m = chat[i];
    if (!m.proposal) return;
    onApply(m.proposal.program);
    onPatch({ chat: chat.map((x, k) => (k === i ? { ...x, applied: true } : x)) });
    toast("ok", "Proposition appliquée. Relis la logique avant de l'exporter.");
  }
  const dismiss = (i: number) => onPatch({ chat: chat.map((x, k) => (k === i ? { ...x, proposal: undefined } : x)) });

  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col px-6">
      <div className="flex-1 space-y-5 py-6">
        {!configured && (
          <div className="card flex items-start gap-3 border-brand/40 bg-brand/5 p-4">
            <Cpu size={18} className="mt-0.5 shrink-0 text-brand" />
            <div className="text-[13px] leading-relaxed">
              <p className="font-medium">Branche un modèle d'IA pour commencer</p>
              <p className="text-muted">Colle une clé API (OpenAI, Anthropic, Gemini…) ou utilise un modèle local avec Ollama — rien ne quitte alors ton poste.</p>
              <button className="btn btn-primary mt-2" onClick={onOpenSettings}>Configurer l'IA</button>
            </div>
          </div>
        )}
        {chat.length === 0 && (
          <div className="pt-6 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-brand/15"><Sparkles className="text-brand" /></div>
            <h2 className="mt-4 text-lg font-semibold">Décris ce que la machine doit faire</h2>
            <p className="mx-auto mt-1 max-w-md text-[13px] text-muted">L'assistant propose les tags et la logique ; tu relis, tu appliques, puis tu exportes vers ton logiciel.</p>
            <div className="mx-auto mt-6 grid max-w-xl gap-2">
              {SUGGESTIONS[program.vendor].map((s) => (
                <button key={s} onClick={() => send(s)} disabled={!configured} className="card px-4 py-2.5 text-left text-[13px] transition-colors hover:border-brand/60 disabled:opacity-50">{s}</button>
              ))}
            </div>
          </div>
        )}
        {chat.map((m, i) => (
          <div key={i} className={`fade-in flex gap-3 ${m.role === "user" ? "flex-row-reverse" : ""}`}>
            <div className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${m.role === "user" ? "bg-raised" : m.error ? "bg-err/15" : "bg-brand/15"}`}>
              {m.role === "user" ? <User size={14} /> : m.error ? <AlertTriangle size={14} className="text-err" /> : <Bot size={14} className="text-brand" />}
            </div>
            <div className={`max-w-[85%] space-y-2 ${m.role === "user" ? "items-end" : ""}`}>
              <div className={`whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-[13.5px] leading-relaxed ${m.role === "user" ? "bg-brand text-[#0b0f14]" : m.error ? "border border-err/40 bg-err/5" : "border border-line bg-panel"}`}>{m.content}</div>
              {m.proposal && (
                <div className="card p-3.5">
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px]">
                    <span className="font-medium">{m.proposal.program.tags.length} tags · {m.proposal.program.routines.length} routine{m.proposal.program.routines.length > 1 ? "s" : ""}</span>
                    {m.proposal.issues.filter((x) => x.level === "error").length > 0 && <span className="text-err">{m.proposal.issues.filter((x) => x.level === "error").length} erreur(s)</span>}
                    {m.proposal.issues.filter((x) => x.level === "warning").length > 0 && <span className="text-warn">{m.proposal.issues.filter((x) => x.level === "warning").length} avertissement(s)</span>}
                    {m.proposal.repaired && <span className="text-muted">corrigée automatiquement</span>}
                  </div>
                  <div className="mt-2.5 flex gap-2">
                    <button className="btn btn-primary" onClick={() => apply(i)}><Check size={14} /> Appliquer au programme</button>
                    <button className="btn" onClick={() => dismiss(i)}><X size={14} /> Ignorer</button>
                  </div>
                  <p className="mt-2 text-[11.5px] text-muted">{scope === "program" ? "Remplace la logique et les tags actuels" : "Ajoute ou remplace seulement l'élément demandé, le reste est conservé"} (annulable). À relire et tester avant toute mise en service.</p>
                </div>
              )}
              {m.applied && <p className="flex items-center gap-1 text-xs text-ok"><Check size={12} /> Appliquée</p>}
            </div>
          </div>
        ))}
        {busy && (
          <div className="flex items-center gap-3 text-[13px] text-muted"><Spinner /> L'assistant réfléchit<span className="dots"><span>.</span><span>.</span><span>.</span></span> <span className="tabular-nums">{secs}s</span>{local && secs > 20 && <span>(un modèle local peut prendre plusieurs minutes)</span>}</div>
        )}
        <div ref={end} />
      </div>

      <div className="sticky bottom-0 -mx-6 border-t border-line bg-bg/90 px-6 py-4 backdrop-blur">
        <div className="mb-2 flex flex-wrap items-center gap-2 text-[12.5px]">
          <span className="text-muted">Générer :</span>
          {SCOPES.map((o) => (
            <button key={o.id} disabled={busy} onClick={() => { setScope(o.id); setTarget(""); }}
              className={`rounded-full border px-3 py-1 transition ${scope === o.id ? "border-brand bg-brand/15 text-brand" : "border-line text-muted hover:text-ink"}`}>{o.label}</button>
          ))}
          {scope !== "program" && (
            <select value={target} onChange={(e) => setTarget(e.target.value)} disabled={busy} className="input !h-8 !w-auto !py-0 text-[12.5px]">
              <option value="">{scope === "routine" ? "Nouvelle routine" : "Nouvelle AOI"}</option>
              {(scope === "routine" ? program.content.routines : program.content.aois).map((x) => <option key={x.name} value={x.name}>Remplacer : {x.name}</option>)}
            </select>
          )}
        </div>
        {(docs.length > 0 || questions.length > 0) && (
          <div className="mb-2 space-y-1.5 text-[12px]">
            {docs.length > 0 && <div className="flex flex-wrap items-center gap-1.5">{docs.map((d, i) => (
              <span key={i} className="flex items-center gap-1 rounded-full border border-line bg-panel px-2.5 py-0.5"><Paperclip size={11} />{d.name}<button aria-label="Retirer" onClick={() => setDocs(docs.filter((_, k) => k !== i))}><X size={11} /></button></span>
            ))}<span className="text-muted">Les documents seront structurés avec ta demande.</span></div>}
            {questions.length > 0 && structured && <details className="rounded-lg border border-warn/40 bg-warn/5 px-3 py-1.5"><summary className="cursor-pointer text-warn">{questions.length} point(s) à confirmer dans la demande</summary><ul className="mt-1 list-disc pl-5 text-muted">{questions.map((q) => <li key={q}>{q}</li>)}</ul></details>}
          </div>
        )}
        <div className="card flex items-end gap-2 p-2 focus-within:border-brand/60">
          <input ref={fileIn} type="file" multiple hidden accept=".pdf,.docx,.xlsx,.txt,.csv,.md" onChange={(e) => attach(e.target.files)} />
          <div className="flex flex-col gap-1">
            <button className="icon-btn" onClick={() => fileIn.current?.click()} title="Joindre un devis / cahier des charges (PDF, DOCX, XLSX, TXT)" aria-label="Joindre un document"><Paperclip size={15} /></button>
            <button className="icon-btn" onClick={doStructure} disabled={busy || (!input.trim() && docs.length === 0)} title="Structurer la demande : objectif, plateforme, portée, documents, contraintes, livrable, points à confirmer" aria-label="Structurer la demande"><Wand2 size={15} /></button>
          </div>
          <textarea value={input} onChange={(e) => { setInput(e.target.value); setStructured(false); }} rows={structured ? 10 : 2} disabled={busy} placeholder={chat.length ? "Demande une modification… (Ctrl+Entrée pour envoyer)" : "Ex. : moteur de pompe avec démarrage retardé de 5 s et défaut thermique…"}
            onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void send(input); } }}
            className="max-h-40 min-h-[44px] flex-1 resize-none bg-transparent px-2 py-1.5 text-[13.5px] outline-none placeholder:text-muted/60" />
          <button className="btn btn-primary !h-9" onClick={() => send(input)} disabled={busy || !input.trim() || !configured} aria-label="Envoyer"><Send size={15} /></button>
        </div>
        <p className="mt-1.5 text-[11px] text-muted">{configured ? (local ? "Modèle local : tes données restent sur ce poste." : "Le cahier des charges et le programme sont envoyés au fournisseur d'IA configuré.") : "Aucun modèle configuré."} L'IA peut se tromper : valide toujours avant mise en service.</p>
      </div>
    </div>
  );
}
