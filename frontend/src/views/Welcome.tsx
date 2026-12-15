import { BookOpen, Cpu, FilePlus2, Upload } from "lucide-react";
import { Logo } from "../components/Sidebar";

export default function Welcome({ empty, onNew, onSamples, onImport, onSettings }: { empty: boolean; onNew: () => void; onSamples: () => void; onImport: () => void; onSettings: () => void }) {
  const Card = ({ icon: I, title, text, onClick, primary }: { icon: typeof Cpu; title: string; text: string; onClick: () => void; primary?: boolean }) => (
    <button onClick={onClick} className={`card p-4 text-left transition-colors hover:border-brand/60 ${primary ? "border-brand/50 bg-brand/5" : ""}`}>
      <I size={20} className="text-brand" /><p className="mt-3 text-sm font-semibold">{title}</p><p className="mt-1 text-xs leading-relaxed text-muted">{text}</p>
    </button>
  );
  return (
    <div className="flex h-full items-center justify-center p-8">
      <div className="max-w-2xl text-center">
        <div className="mx-auto w-fit"><Logo size={56} /></div>
        <h1 className="mt-5 text-3xl font-semibold tracking-tight">AutoLogik</h1>
        <p className="mx-auto mt-2 max-w-md text-[14px] leading-relaxed text-muted">Décris la séquence, l'IA propose les tags et la logique, tu valides l'aperçu et tu exportes vers Studio 5000, TIA Portal ou Machine Expert.</p>
        <div className="mt-8 grid gap-3 text-left sm:grid-cols-2">
          <Card primary icon={FilePlus2} title="Nouveau programme" text="Rockwell, Siemens ou Schneider." onClick={onNew} />
          <Card icon={Cpu} title="Configurer l'IA" text="Clé API d'un fournisseur ou Ollama en local." onClick={onSettings} />
          <Card icon={Upload} title="Importer un L5X" text="Reprends un export Studio 5000 existant." onClick={onImport} />
          {empty && <Card icon={BookOpen} title="Charger des exemples" text="Quatre programmes de démonstration." onClick={onSamples} />}
        </div>
      </div>
    </div>
  );
}
